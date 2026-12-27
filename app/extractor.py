import re


def extract_field(pattern, text):
    match = re.search(pattern, text, re.I | re.M)
    return match.group(1).strip() if match else None


def extract_claim(text):
    # Keep matches on their own line. Some ID cards OCR as a column of labels.
    patient = extract_field(r"(?:Patient(?: name)?|Name|Member)[ \t]*:[ \t:—-]*([^\n]+)", text)
    if not re.search(r"\w", patient or "") and re.search(r"Member:", text, re.I):
        patient = extract_field(r"Sum insured:\s*\n\s*([A-Za-z][A-Za-z .'-]+)\n", text)
    if patient:
        patient = re.split(r"\s+(?:Collected|Age|Date)\s*:", patient, flags=re.I)[0].strip(" .:—-")
    diagnosis = extract_field(r"Diagnosis:[ \t]*(.+)", text)
    if diagnosis:
        diagnosis = diagnosis.lstrip("‘’' \t")
        diagnosis = re.sub(r"\s*\([A-Z$][0-9OQ]\d(?:\.\w+)?\)\s*$", "", diagnosis, flags=re.I)
        diagnosis = re.sub(r"^\d\s+(?=[A-Z])", "", diagnosis)
    # A noisy age/sex token such as "92./" is not a reliable numeric age.
    # Retain genuine age conflicts across documents, but ignore malformed tokens.
    age = extract_field(r"\bAge(?:\s*/\s*Sex)?\s*:[ \t]*(\d{1,3})(?!\d|\.[ \t]*/)\b", text)
    money = re.sub(r"(?<=\d)[ \t]*,[ \t]*(?=\d)", "", text)
    total = extract_field(r"^[ \t]*(?:GRAND )?TOTAL(?: AMOUNT)?[ \t:]*(?:INR|Rs\.?|₹)?[ \t]*(\d+(?:\.\d{1,2})?)", money)
    room = extract_field(r"\bRoom:[ \t]*(.+)", money)
    rent = extract_field(r"(?:@|Rs|INR|₹)[^0-9\n]*(\d+(?:\.\d+)?)", room or "")
    stamp = r"[ \t:-]*(\d{4}-\d{2}-\d{2})"
    return {
        "patient_name": patient or None,
        "age": int(age) if age else None,
        "policy_number": extract_field(r"Policy No[.: \t]+([A-Z0-9-]+)", text),
        "admission_date": extract_field(r"(?:Admitted|(?:Date of )?Admission(?: Date)?)" + stamp, text),
        "discharge_date": extract_field(r"(?:Discharged|(?:Date of )?Discharge(?: Date)?)" + stamp, text),
        "diagnosis": diagnosis,
        "procedure": extract_field(r"Procedure:[ \t]*(.+)", text),
        "total_billed": float(total) if total else None,
        "actual_room_rent": float(rent) if rent else None,
        "is_icu": "icu" in room.lower() if room else None,
        "bill_number": extract_field(r"(?:Bill|Invoice) (?:No\.?|Number):[ \t]*(\S+)", text),
    }
