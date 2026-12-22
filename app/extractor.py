
import re


def extract_field(pattern, text):
    match = re.search(pattern, text)

    if match:
        return match.group(1).strip()

    return None


def extract_claim(text):

    patient = patient = extract_field(
    r"(?:Patient|Name|Member):[ \t]*(.+)",
    text
)
    policy = extract_field(r"Policy No:[ \t]*(.+)", text)
    admitted = extract_field(r"Admitted:[ \t]*(.+)", text)
    discharged = extract_field(r"Discharged:[ \t]*(.+)", text)
    diagnosis = extract_field(
    r"Diagnosis:[ \t]*(.+)",
    text
)
    total = extract_field(r"TOTAL[ \t]*([\d,]+(?:\.\d{2})?)", text)

    if total is not None:
        total = float(total.replace(",", ""))

    claim = {
        "patient_name": patient,
        "policy_number": policy,
        "admission_date": admitted,
        "discharge_date": discharged,
        "diagnosis" :diagnosis,
        "total_billed": total
    }

    return claim
