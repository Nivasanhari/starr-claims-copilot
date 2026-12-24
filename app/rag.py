
from pathlib import Path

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


def explain_policy(policy, question):

    context = retrieve_policy(policy)

    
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
