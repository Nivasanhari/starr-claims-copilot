
def classify_document(text):

    text = text.lower()

    if "final bill" in text or "invoice" in text:
        return "bill"

    elif "discharge summary" in text:
        return "discharge"

    elif "prescription" in text or "rx " in text:
        return "prescription"

    elif "member" in text and "policy no" in text:
        return "id"

    elif "diagnostics lab" in text or "lab report" in text or "haemoglobin" in text:
        return "lab"

    else:
        return "other"
