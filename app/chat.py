"""Extractive officer chat over the selected claim's page evidence."""
import re

from app.llm import ask_llm, provider

STOP = set("the was what which where when is are for of and did does do have this that a an in on "
           "how much show me my patient claim document documents tell please".split())
SYNONYMS = {
    "admit": "admitted admission", "admitted": "admission", "discharged": "discharge",
    "diagnosed": "diagnosis", "condition": "diagnosis", "disease": "diagnosis",
    "charged": "billed", "bill": "billed total", "cost": "amount total",
    "medicine": "pharmacy", "medicines": "pharmacy", "surgery": "procedure surgeon",
    "hospitalized": "admission discharge", "stay": "admission discharge",
    "patient": "name", "who": "name", "room": "rent",
}


QUESTION_WORDS = STOP | set(
    "a an were been be any amount billed charged charge charges cost costs "
    "listed recorded paid pay spend spent there about it equal "
    "exactly rupee rupees inr rs really can could you i they we find fee fees".split()
)
ITEM_SUFFIXES = {"charge", "charges", "cost", "costs", "fee", "fees"}
ALIASES = {
    "attendants": "attendant", "attender": "attendant", "attenders": "attendant",
    "phone": "telephone", "phones": "telephone", "telephones": "telephone",
    "diets": "diet", "medicines": "pharmacy", "medicine": "pharmacy",
    "patient": "patient name", "name": "patient name",
    "admitted": "admission date", "admission": "admission date",
    "discharged": "discharge date", "discharge": "discharge date",
    "diagnosed": "diagnosis", "policy no": "policy number",
    "invoice number": "bill number", "bill no": "bill number",
    "room rent": "actual room rent", "icu": "is icu",
    "total bill": "total billed", "bill total": "total billed",
    "total billed": "total billed", "total": "total billed",
}
MONEY_FIELDS = {"total billed", "actual room rent"}


def normalized_label(text):
    words = re.findall(r"[^\W_]+", text.casefold())
    while words and words[-1] in ITEM_SUFFIXES:
        words.pop()
    label = " ".join(words)
    return ALIASES.get(label, label)


def lookup_target(question):
    text = question.casefold()
    if re.search(r"\b(?:and|or|versus|vs|why|compare|explain|difference|between)\b", text):
        return ""
    # A qualifier after a named item may require evidence from several fields.
    qualifier = re.search(r"\b(\w+) (?:charges?|fees?|costs?) for\b", text)
    if qualifier and qualifier[1] not in QUESTION_WORDS:
        return ""
    text = re.sub(r"(?<!\w)\d[\d,]*(?:\.\d+)?(?!\w)", " ", text)
    words = re.findall(r"[^\W_]+", text)
    # Keep phrases such as "total billed" intact when they name a field.
    phrase = " ".join(words)
    if phrase in ALIASES:
        return ALIASES[phrase]
    return normalized_label(" ".join(word for word in words if word not in QUESTION_WORDS))


def direct_answer(sources, target):
    matches = [source for label, source in sources if normalized_label(label) == target]
    if not matches:
        return None
    values = list(dict.fromkeys(source["text"].split(" = ", 1)[1] for source in matches))
    return {"answer": f"Deterministic lookup. {target.capitalize()}: {', '.join(values)}.",
            "sources": matches}


def evidence(detail):
    for doc in detail["documents"]:
        index, page = doc["file_index"], doc["page"]
        for field, value in doc["extracted_data"].items():
            if value is not None:
                label = field.replace("_", " ")
                if label in MONEY_FIELDS:
                    value = f"INR {value:.2f}"
                yield label, dict(file=index, page=page, kind=doc["document_type"],
                                  text=f"{label} = {value}")
    for item in detail["billing_items"]:
        yield item["name"], dict(file=item["file"], page=item["page"], kind="bill",
                                 text=f"{item['name']} = INR {item['amount']:.2f}")


def answer(detail, question):
    sources = list(evidence(detail))
    target = lookup_target(question)
    if target:
        result = direct_answer(sources, target)
        if result:
            return result
        if (target in ALIASES.values() or
                re.search(r"\b(?:how much|charged|charges?|fees?|cost|amount|billed)\b",
                          question, re.IGNORECASE)):
            return {"answer": f"{target.capitalize()} was not found in extracted data.",
                    "sources": []}
    words = set(re.findall(r"\w+", question.lower()))
    terms = words - STOP
    for word in words:
        if word != "patient" or not terms:
            terms.update(SYNONYMS.get(word, "").split())
    candidates = []
    for _, source in sources:
        score = len(terms.intersection(re.findall(r"\w+", source["text"].lower())))
        if score:
            candidates.append((score, source))
    ranked = [s for _, s in sorted(candidates, key=lambda pair: -pair[0])[:8]]
    if not ranked:
        return {"answer": "No matching item or field was found in extracted data.", "sources": []}
    method = "Keyword-matched evidence"
    # Free-text officer questions and OCR labels stay on the VM.
    if provider() == "ollama" and len(ranked) > 1:
        # Rank field labels only. Never pass field values or patient records to the model.
        labels = "\n".join(f"{i} {s['kind']} {s['text'].split(' = ')[0]}" for i, s in enumerate(ranked))
        try:
            result = ask_llm(f"Question: {question}\nFields:\n{labels}",
                             "Return only the comma-separated indices of relevant fields, best first.")
            ids = [int(n) for n in re.findall(r"\b\d\b", result) if int(n) < len(ranked)]
            if ids:
                ranked = [ranked[i] for i in dict.fromkeys(ids + list(range(len(ranked))))]
                method = "Model-assisted evidence ranking"
        except Exception:
            pass  # Keyword matches remain available offline.
    return {"answer": method + " from this claim. Verify the linked pages.", "sources": ranked[:5]}
