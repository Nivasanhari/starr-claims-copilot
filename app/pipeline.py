import json
from pathlib import Path

from app.merger import merge_claims
from app.ocr import extract_text
from app.classifier import classify_document
from app.extractor import extract_claim
from app.billing import extract_line_items
from app.rules import adjudicate_claim
from app.fraud import detect_fraud, get_file_hash
from app.rag import explain_policy


def process_documents(files, policy_details=None):

    billing_items = []
    discharge_summaries = []
    results = []
    documents = []

    seen_hashes = {}
    duplicate_documents = []

    for file_path, original_name in files:

        file = Path(file_path)

        if file.suffix.lower() not in [
            ".pdf", ".jpg", ".jpeg", ".png"
        ]:
            continue

        # 1. Duplicate detection

        fingerprint = get_file_hash(file)

        if fingerprint in seen_hashes:

            duplicate_documents.append({
                "original": seen_hashes[fingerprint],
                "duplicate": original_name
            })

            continue

        seen_hashes[fingerprint] = original_name

        # 2. OCR and classification

        text = extract_text(file)

        document_type = classify_document(text)

        # 3. Billing and discharge extraction

        if document_type == "bill":

            billing_items.extend(
                extract_line_items(text)
            )

        elif document_type == "discharge":

            discharge_summaries.append(text)

        # 4. Claim field extraction

        claim = extract_claim(text)

        results.append({
            **claim,
            "file_name": original_name,
            "document_type": document_type
        })

        documents.append({
            "filename": original_name,
            "document_type": document_type,
            "extracted_data": claim
        })

    if not results:

        return {
            "status": "review_required",
            "reason": "No supported documents processed"
        }

    # 5. Merge claim information

    final_claim = merge_claims(results)

    # 6. Fraud detection

    fraud_flags = detect_fraud(
        final_claim,
        billing_items,
        results
    )

    if duplicate_documents:

        fraud_flags.append("duplicate_documents")

    response = {
        "total_documents": len(documents),
        "documents": documents,
        "claim": final_claim,
        "billing_items": billing_items,
        "fraud": {
            "flags": fraud_flags,
            "duplicate_documents": duplicate_documents,
            "review_required": bool(fraud_flags)
        },
        "status": "processed"
    }

    # 7. Route suspicious claims for review

    if fraud_flags:

        response["status"] = "review_required"
        response["reason"] = "Claim anomaly detected"

        return response

    # 8. Insurance adjudication

    if policy_details is not None:

        if not billing_items or not all([
            final_claim.get("admission_date"),
            final_claim.get("discharge_date"),
            final_claim.get("total_billed") is not None
        ]):

            response["status"] = "review_required"
            response["reason"] = "Missing claim information"

            return response

        extracted_total = sum(
            item["amount"] for item in billing_items
        )

        if abs(
            extracted_total - final_claim["total_billed"]
        ) > 0.01:

            response["status"] = "review_required"
            response["reason"] = "Billing total mismatch"

            return response

        response["decision"] = adjudicate_claim(
            items=billing_items,
            **policy_details,
            admission_date=final_claim["admission_date"],
            discharge_date=final_claim["discharge_date"],
            discharge_summary="\n".join(discharge_summaries)
        )

        # 9. RAG policy explanation

        if response["decision"]["rule_version"] == "2026":

            try:

                explanation = explain_policy(
                    policy_details["policy"],
                    """
                    Explain the policy rules for
                    non-payable items, room rent,
                    proportionate deductions and co-pay.

                    Cite the relevant clauses.
                    Do not calculate payable amounts
                    or approve the claim.
                    """
                )

                response["rag"] = {
                    "model": "qwen3:4b-instruct-2507-q4_K_M",
                    "status": "completed",
                    "explanation": explanation
                }

            except Exception:

                response["rag"] = {
                    "status": "unavailable",
                    "officer_review_required": True
                }

        else:

            response["rag"] = {
                "status": "policy_version_review_required",
                "officer_review_required": True
            }

    return response


if __name__ == "__main__":

    claim_folder = Path("data/claims/CLM001")

    files = [
        (file, file.name)
        for file in sorted(claim_folder.iterdir())
        if file.is_file()
    ]

    result = process_documents(files)

    print(json.dumps(result, indent=4))