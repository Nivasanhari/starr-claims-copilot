
from pathlib import Path
import re

from app.ocr import extract_text
from app.llm import ask_llm, provider, ModelUnavailable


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


def cited_explanation(decision, *, rank=True):
    """Rank applicable policy excerpts when available. Display only source text."""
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
    if not required.issubset(clauses):
        raise ValueError("Source clause unavailable")
    selected = ""
    if rank:
        prompt = "\n".join(f"{key} {clauses[key]}" for key in sorted(required))
        if provider() == "ollama" and required:
            selected = ask_llm(prompt, "Select the clause that applies first in calculation order.",
                               clause_ids=sorted(required))
        elif provider() != "ollama":
            selected = ask_llm(prompt, "Rank applicable clauses in calculation order. "
                           "Return only a comma-separated list of clause numbers, including M7 if relevant.")
    keys = re.findall(r"\b(?:[1-7]\.\d|M7)\b", selected)
    # Rank verified citations with the model. Always include the rules actually applied.
    ordered = dict.fromkeys(["M7", *keys, *sorted(required)])
    return "\n\n".join(f"[{key}] {clauses[key]}" for key in ordered if key in required)


def explain_policy(policy, question, version="2026"):

    if provider() != "ollama":
        raise ModelUnavailable("Free-form policy questions are local only")
    clauses = policy_clauses(policy, version)
    terms = set(re.findall(r"\w{3,}", question.lower())) - {
        "does", "the", "what", "are", "for", "policy", "cover", "and", "this"}
    ranked = sorted(clauses, key=lambda key: -len(
        terms.intersection(re.findall(r"\w+", clauses[key].lower()))))
    instruction = "Select one clause ID answering the question, or NONE. Return only the ID."
    prompt = f"Question: {question}\n"
    candidates = []
    for key in ranked:
        excerpt = f"{key} {clauses[key]}\n"
        if len((instruction + prompt + excerpt).encode("utf-8")) <= 900:
            candidates.append(key)
            prompt += excerpt
    if candidates:
        key = ask_llm(prompt, instruction, clause_ids=[*candidates, "NONE"]).strip()
        if key in candidates:
            return f"[{key}] {clauses[key]}"
    return "Insufficient information"


if __name__ == "__main__":

    answer = explain_policy(
        "Starr Smart Health",
        "Does the policy cover dental implants?"
    )

    print(answer)
