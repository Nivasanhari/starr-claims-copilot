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


def evidence(detail):
    for doc in detail["documents"]:
        index, page = doc["file_index"], doc["page"]
        for field, value in doc["extracted_data"].items():
            if value is not None:
                yield dict(file=index, page=page, kind=doc["document_type"],
                           text=f"{field.replace('_', ' ')} = {value}")
    for item in detail["billing_items"]:
        yield dict(file=item["file"], page=item["page"], kind="bill",
                   text=f"{item['name']} = INR {item['amount']:.2f}")


def answer(detail, question):
    words = set(re.findall(r"\w+", question.lower()))
    terms = words - STOP
    for word in words:
        if word != "patient" or not terms:
            terms.update(SYNONYMS.get(word, "").split())
    candidates = []
    for source in evidence(detail):
        score = len(terms.intersection(re.findall(r"\w+", source["text"].lower())))
        if score:
            candidates.append((score, source))
    ranked = [s for _, s in sorted(candidates, key=lambda pair: -pair[0])[:8]]
    if not ranked:
        return {"answer": "No matching extracted evidence. Check the source pages.", "sources": []}
    method = "Extracted evidence"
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
                method = "Model-ranked evidence"
        except Exception:
            pass  # Keyword matches remain available offline.
    return {"answer": method + " from this claim. Verify the linked pages.", "sources": ranked[:5]}
