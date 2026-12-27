
from pathlib import Path
import re

from app.ocr import extract_text
from app.llm import ask_llm


POLICIES = {
    "starr smart health": "smart_policy_wording.pdf",
    "starr family floater": "family_policy_wording.pdf",
    "starr senior care": "senior_policy_wording.pdf"
}


def retrieve_policy(policy):

    policy = policy.lower().strip()

    if policy not in POLICIES:
        raise ValueError("Unknown policy")

    path = Path("data/policies") / POLICIES[policy]

    return extract_text(path)


M7 = ("Effective for admissions from 2027-01-01. Same-day or explicitly day-care claims "
      "are exempt from room limits and proportional deductions (4.1 and 4.2). "
      "For both inpatient and day-care non-network claims add 15 percentage points "
      "to the plan co-pay (6.1), with a combined maximum of 30%.")


def policy_clauses(policy, version):
    text = " ".join(retrieve_policy(policy).split())
    sections = re.split(r"(?<!\S)([1-7]\.\d)\s+", text)
    clauses = {}
    for key, wording in zip(sections[1::2], sections[2::2]):
        clauses[key] = re.split(r"\s[2-7]\. [A-Z]", wording, maxsplit=1)[0].strip()
    if version == "2027":
        clauses["M7"] = M7
    return clauses


def cited_explanation(decision):
    """Let Qwen select relevant supporting clauses. Display only source text."""
    clauses = policy_clauses(decision["policy"], decision["rule_version"])
    reasons = [decision["decision_reason"]] + [line["reason"] for line in decision["line_items"]]
    evidence = " ".join(dict.fromkeys(reasons))
    required = set(re.findall(r"\b(?:[1-7]\.\d|M7)\b", evidence))
    if decision["rule_version"] == "2027":
        required.add("M7")
    if decision["decision"] == "query":
        required.add("7.4")
    if "4.2" in required:
        required.add("4.1")
    context = "\n".join(f"{key} {text}" for key, text in clauses.items())
    selected = ask_llm(f"{context}\nCalculation reasons: {evidence}",
                       "Select the most relevant policy clauses for the calculation. "
                       "Return only a comma-separated list of clause numbers, including M7 if relevant.")
    keys = re.findall(r"\b(?:[1-7]\.\d|M7)\b", selected)
    # Rank verified citations with the model. Always include the rules actually applied.
    ordered = dict.fromkeys(["M7", *keys, *sorted(required)])
    if not required.issubset(clauses):
        raise ValueError("Source clause unavailable")
    return "\n\n".join(f"[{key}] {clauses[key]}" for key in ordered if key in required)


def explain_policy(policy, question, version="2026"):

    context = retrieve_policy(policy)
    if version == "2027":
        context += "\nM7 amendment: " + M7

    
    system_prompt = """
You are a health insurance policy assistant.

Follow these mandatory rules:

1. Answer only using the supplied policy document.
2. Cite the clause supporting your conclusion.
3. Do not assume missing information means exclusion.
4. Distinguish explicit coverage from explicit exclusion.
5. If the policy does not clearly answer the question,
   respond with "Insufficient information".
6. Recommend officer review when uncertain.
7. Do not invent policy conditions.
8. Do not make final claim approval decisions.
9. Keep your conclusion consistent with the evidence.

Return:
- Answer
- Relevant clause
- Reason
- Officer review required: Yes or No
"""


    prompt = f"""
Policy document:
{context}

Question:
{question}
"""

    return ask_llm(prompt, system_prompt)


if __name__ == "__main__":

    answer = explain_policy(
        "Starr Smart Health",
        "Does the policy cover dental implants?"
    )

    print(answer)
