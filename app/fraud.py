
from datetime import date
import hashlib
import re
from pathlib import Path
def get_file_hash(file_path):

    return hashlib.sha256(
        Path(file_path).read_bytes()
    ).hexdigest()


def detect_duplicate_files(claim_folder):

    seen_hashes = {}
    duplicates = []

    folder = Path(claim_folder)

    for file in sorted(folder.iterdir()):

        if not file.is_file():
            continue

        if file.suffix.lower() not in [
            ".pdf", ".jpg", ".jpeg", ".png"
        ]:
            continue

        fingerprint = get_file_hash(file)

        if fingerprint in seen_hashes:

            duplicates.append({
                "original": seen_hashes[fingerprint],
                "duplicate": file.name
            })

        else:

            seen_hashes[fingerprint] = file.name

    return duplicates

def normalize_name(name):
    # Tesseract frequently confuses uppercase I and lowercase l.
    return re.sub(r"[\W_]+", "", name.casefold()).replace("l", "i")


def bill_keys(text, number, fingerprint):
    canonical = re.sub(r"\s+", "", text.casefold())
    keys = ["file:" + fingerprint, "page:" + hashlib.sha256(canonical.encode()).hexdigest()]
    if number:
        keys.append("bill:" + hashlib.sha256(number.upper().encode()).hexdigest())
    return keys


def detect_fraud(claim, items, documents, policy=None):

    flags = []

    # 1. Impossible dates

    for record in [claim, *documents]:
        admission = record.get("admission_date")
        discharge = record.get("discharge_date")
        try:
            start = date.fromisoformat(admission) if admission else None
            end = date.fromisoformat(discharge) if discharge else None
            if start and end and end < start:
                flags.append("impossible_dates")
                break
        except ValueError:
            flags.append("impossible_dates")
            break

    # 2. Billing amount mismatch

    declared_total = claim.get("total_billed")

    if declared_total is not None and items:

        calculated_total = sum(
            item["amount"] for item in items
        )

        if abs(declared_total - calculated_total) > 1:
            flags.append("total_mismatch")

    # 3. Patient name mismatch

    policy = policy or {}
    names = {normalize_name(policy["member_name"])} if policy.get("member_name") else set()
    ages = {policy["age"]} if policy.get("age") is not None else set()

    for document in documents:

        if document.get("document_type") not in [
            "bill", "discharge", "id"
        ]:
            continue

        name = document.get("patient_name")

        if name:
            names.add(normalize_name(name))
        if document.get("age") is not None:
            ages.add(document["age"])

    if len(names) > 1 or len(ages) > 1:
        flags.append("name_age_mismatch")

    return flags



if __name__ == "__main__":

    claim = {
        "patient_name": "Example Member",
        "admission_date": "2026-11-27",
        "discharge_date": "2026-11-21",
        "total_billed": 50000
    }

    items = [
        {"name": "Room rent", "amount": 30000},
        {"name": "Pharmacy", "amount": 10000}
    ]

    documents = [
        {
            "document_type": "bill",
            "patient_name": "Example Member"
        },
        {
            "document_type": "discharge",
            "patient_name": "Different Member"
        }
    ]

    print(detect_fraud(claim, items, documents))
    print(
    detect_duplicate_files("data/claims/CLM001"))
