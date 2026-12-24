
from datetime import date
import hashlib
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

def detect_fraud(claim, items, documents):

    flags = []

    # 1. Impossible dates

    admission = claim.get("admission_date")
    discharge = claim.get("discharge_date")

    if admission and discharge:

        try:
            if date.fromisoformat(discharge) < date.fromisoformat(admission):
                flags.append("impossible_dates")

        except ValueError:
            flags.append("impossible_dates")

    # 2. Billing amount mismatch

    declared_total = claim.get("total_billed")

    if declared_total is not None and items:

        calculated_total = sum(
            item["amount"] for item in items
        )

        if abs(declared_total - calculated_total) > 1:
            flags.append("total_mismatch")

    # 3. Patient name mismatch

    names = set()

    for document in documents:

        if document.get("document_type") not in [
            "bill", "discharge", "id"
        ]:
            continue

        name = document.get("patient_name")

        if name:
            names.add(" ".join(name.lower().split()))

    if len(names) > 1:
        flags.append("name_age_mismatch")

    return flags



if __name__ == "__main__":

    claim = {
        "patient_name": "Geeta Menon",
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
            "patient_name": "Geeta Menon"
        },
        {
            "document_type": "discharge",
            "patient_name": "Ravi Kumar"
        }
    ]

    print(detect_fraud(claim, items, documents))
    print(
    detect_duplicate_files("data/claims/CLM001"))
