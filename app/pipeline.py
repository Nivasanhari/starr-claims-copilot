"""One ingestion and adjudication path for uploads, queued jobs and evaluation."""
import json
from datetime import date
from pathlib import Path

from app.merger import merge_claims
from app.ocr import extract_pages
from app.classifier import classify_document
from app.extractor import extract_claim
from app.billing import extract_line_items
from app.rules import adjudicate_claim
from app.policy_version import get_claim_type
from app.fraud import detect_fraud, get_file_hash, bill_keys, normalize_name
from app.rag import cited_explanation
from app.llm import ModelUnavailable, model_name

FIELDS = ("patient_name", "admission_date", "discharge_date", "diagnosis", "total_billed")


def ingest(files, progress=None):
    seen, seen_pages = {}, {}
    bill_fingerprints = set()
    duplicate_bill = False
    pages, items, duplicates, summaries, keys = [], [], [], [], []
    for index, (path, name) in enumerate(files):
        if Path(path).suffix.lower() not in {".pdf", ".jpg", ".jpeg", ".png"}:
            continue
        fingerprint = get_file_hash(path)
        if fingerprint in seen:
            duplicates.append({
                "original": seen[fingerprint],
                "duplicate": name
            })

            if fingerprint in bill_fingerprints:
                duplicate_bill = True

            continue
        seen[fingerprint] = name
        previous = None
        for number, text in enumerate(extract_pages(path), 1):
            kind = classify_document(text)
            lines = extract_line_items(text) if kind in ("bill", "other") else []
            if previous == "bill" and kind == "other" and lines:
                kind = "bill"
            previous = kind
            claim = extract_claim(text)
            if kind == "bill":
                bill_fingerprints.add(fingerprint)

                identifiers = bill_keys(
                    text, claim["bill_number"], fingerprint
                )

                if identifiers[1] in seen_pages:
                    duplicates.append({
                        "original": seen_pages[identifiers[1]],
                        "duplicate": name
                    })
                    duplicate_bill = True
                    continue

                seen_pages[identifiers[1]] = name
                keys.extend(identifiers)

                items.extend({
                    **item,
                    "file": index,
                    "page": number
                } for item in lines)
            elif kind == "discharge":
                summaries.append(text)
            pages.append(dict(filename=name, file_index=index, page=number, document_type=kind,
                              extracted_data=claim))
        if progress:
            progress(index + 1, len(files))
    return pages, items, duplicates, summaries, sorted(set(keys)), duplicate_bill


def process_documents(
    files,
    policy_details=None,
    *,
    explain=True,
    register_bills=None,
    progress=None
):
    pages, items, duplicates, summaries, keys, duplicate_bill = ingest(
        files, progress
    )
    records = [dict(**p["extracted_data"], file_name=p["filename"], document_type=p["document_type"],
                    page=p["page"], file_index=p["file_index"]) for p in pages]
    claim = merge_claims(records)
    terms = dict(policy_details or {})
    flags = detect_fraud(claim, items, records, terms)
    cross_claim_duplicate = bool(
        register_bills and keys and register_bills(keys)
    )

    if duplicate_bill or cross_claim_duplicate:
        flags.append("duplicate_bill")
    member = terms.pop("member_name", None)
    number = terms.pop("policy_number", None)
    if member and claim["patient_name"] and normalize_name(member) == normalize_name(claim["patient_name"]):
        claim["patient_name"] = member
    review = []
    if not pages:
        review.append("No supported documents processed")
    if flags:
        review.append("Review document inconsistencies (7.4)")
    if number and claim["policy_number"] and number != claim["policy_number"]:
        review.append("Policy number differs from bill")
    response = {
        "total_documents": len({p["file_index"] for p in pages}), "documents": pages,
        "claim": claim, "billing_items": items, "status": "processed",
        "fraud": {"flags": flags, "duplicate_documents": duplicates,
                  "review_required": bool(flags or duplicates)},
    }
    summary = "\n".join(summaries)
    try:
        response["claim_type"] = get_claim_type(claim["admission_date"], claim["discharge_date"], summary)
    except (TypeError, ValueError):
        response["claim_type"] = "inpatient"
    if policy_details is not None:
        if not items or any(claim[f] in (None, "") for f in FIELDS):
            review.append("Missing billing or clinical evidence")
        elif not terms:
            review.append("Policy unavailable")
        else:
            if not terms.get("first_policy_start"):
                review.append("First policy start date required to verify waiting periods")
            terms.setdefault("actual_room_rent", claim["actual_room_rent"])
            terms.setdefault("is_icu", claim["is_icu"])
            if response["claim_type"] == "daycare":
                terms["actual_room_rent"] = 0
            if response["claim_type"] != "daycare" and not (terms["actual_room_rent"] or 0) > 0:
                review.append("Daily room charge required")
            else:
                try:
                    date.fromisoformat(claim["discharge_date"])
                    response["decision"] = adjudicate_claim(
                        items, **terms, admission_date=claim["admission_date"],
                        discharge_date=claim["discharge_date"], discharge_summary=summary,
                        diagnosis=claim["diagnosis"], procedure=claim["procedure"] or "",
                        provisional="impossible_dates" in flags)
                except ValueError as exc:
                    review.append(str(exc))
    if review or (duplicates and policy_details is None):
        response.update(status="review_required", reason=". ".join(review) or "Duplicate documents")
        if "decision" in response:
            response["decision"]["decision"] = "query"
    if explain and "decision" in response:
        response["rag"] = explain_decision(response["decision"])
    return response


def explain_decision(decision):
    try:
        try:
            answer = cited_explanation(decision)
        except ModelUnavailable:
            return dict(model=None, status="policy_only", explanation=cited_explanation(decision, rank=False))
        return dict(model=model_name(), status="completed", explanation=answer)
    except Exception:
        return dict(status="unavailable", officer_review_required=True)


def evaluator_result(detail):
    decision = detail.get("decision", {})
    fields = {k: detail["claim"].get(k) or (0 if k == "total_billed" else "") for k in FIELDS}
    return {"decision": decision.get("decision", "query"),
            "payable_amount": decision.get("payable_amount", 0),
            "fields": fields, "fraud_flags": detail["fraud"]["flags"],
            "claim_type": detail["claim_type"]}


if __name__ == "__main__":
    folder = Path("data/claims/CLM001")
    print(json.dumps(process_documents([(f, f.name) for f in sorted(folder.iterdir())]), indent=4))
