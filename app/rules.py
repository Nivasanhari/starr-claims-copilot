import re
from datetime import date
from calendar import monthrange

from app.policy_version import (
    get_rule_version,
    get_claim_type,
    get_versioned_copay
)
PLANS = {"SMART": "Starr Smart Health", "FAMILY": "Starr Family Floater",
         "SENIOR": "Starr Senior Care"}
CATARACT = {"starr smart health": 40000, "starr family floater": 35000,
            "starr senior care": 30000}


def policy_terms(metadata, network):
    plan = metadata["Plan"].strip()
    policy = PLANS.get(plan.upper(), plan)
    if policy.lower() not in CATARACT:
        raise ValueError("Unknown policy")
    age = int(metadata["Age"])
    insured = float(metadata["SumInsured"])
    if not 0 <= age <= 125 or not 0 < insured < float("inf"):
        raise ValueError("Invalid policy data")
    return dict(policy=policy, age=age, sum_insured=insured, network=network,
                first_policy_start=metadata.get("FirstPolicyStartDate"),
                member_name=metadata.get("MemberName"),
                policy_number=metadata.get("PolicyNumber"))


def coverage_reason(admission, start, clinical):
    """Use the calendar anniversary for 24 months, including leap-day starts."""
    if re.search(r"\b(?:possible|suspected|no evidence of|rule out|denies|no|not)\s+"
                 r"(?:an? )?(?:accident|cosmetic|self[- ]inflicted|treatment outside|cataract|"
                 r"inguinal hernia|knee replacement|hysterectomy|kidney stone)", clinical, re.I):
        raise ValueError("Uncertain clinical evidence requires review")
    if re.search(r"\b(cosmetic (treatment|surgery|procedure)|self[- ]inflicted injur\w+|"
                 r"(treatment|treated) outside india)\b", clinical, re.I):
        return "Excluded treatment (5.2)"
    if not start:
        return None
    first = date.fromisoformat(start)
    if admission < first:
        return "Admission before policy start (3.1)"
    if (admission - first).days < 30 and not re.search(r"\b(accident(?:al)?|RTA)\b", clinical, re.I):
        if re.search(r"\b(fracture|injury|trauma|burns?)\b", clinical, re.I):
            raise ValueError("Verify accident evidence for initial waiting period (3.1)")
        return "Initial illness waiting period (3.1)"
    anniversary = first.replace(year=first.year + 2,
                                day=min(first.day, monthrange(first.year + 2, first.month)[1]))
    if admission < anniversary and re.search(
        r"\b(cataract\w*|inguinal hernia|knee replacement|hysterectomy|kidney stones?)\b",
        clinical, re.I
    ):
        return "24-month waiting period (3.2)"
    return None

NON_PAYABLE = [
    "admission kit",
    "toiletries",
    "attendant charges",
    "documentation charges",
    "gloves",
    "diet charges for attendant",
    "telephone charges",
    "cosmetic charges"
]

PROPORTIONAL_ITEMS = [
    "room rent",
    "nursing charges",
    "doctor visit charges",
    "surgeon fees",
    "anaesthetist fees",
    "ot charges"
]


def get_copay_rate(policy, age):

    policy = policy.lower().strip()

    if policy == "starr smart health":
        return 0.1 if age >= 61 else 0.0

    elif policy == "starr family floater":
        return 0.0

    elif policy == "starr senior care":
        return 0.2

    else:
        raise ValueError("Unknown policy")


def get_room_limit(policy, sum_insured, is_icu=False):

    policy = policy.lower().strip()

    if policy == "starr smart health":
        return sum_insured * (0.02 if is_icu else 0.01)

    elif policy == "starr family floater":
        return 12000 if is_icu else 6000

    elif policy == "starr senior care":
        return 10000 if is_icu else 5000

    else:
        raise ValueError("Unknown policy")


def calculate_room_ratio(actual_room_rent, room_limit):

    if actual_room_rent <= 0:
        raise ValueError("Room rent must be positive")

    if room_limit <= 0:
        raise ValueError("Room limit must be positive")

    return min(1.0, room_limit / actual_room_rent)


def calculate_payable(items):

    total_billed = 0
    total_deductions = 0
    excluded_items = []

    for item in items:

        name = item["name"].lower().strip()
        amount = item["amount"]

        total_billed += amount

        if name in NON_PAYABLE:
            total_deductions += amount
            excluded_items.append(item)

    return {
        "total_billed": total_billed,
        "total_deductions": total_deductions,
        "payable_amount": total_billed - total_deductions,
        "excluded_items": excluded_items
    }


def apply_proportional_deduction(items, ratio):

    updated_items = []

    for item in items:

        name = item["name"].lower().strip()
        amount = item["amount"]

        if name in NON_PAYABLE:
            eligible = 0
            reason = "Non-payable item - Clause 5.1"

        elif name in PROPORTIONAL_ITEMS and ratio < 1:
            eligible = round(amount * ratio, 2)
            reason = "Room limit (4.1)" if name == "room rent" else "Proportional deduction (4.2)"

        else:
            eligible = amount
            reason = "No deduction under applied rules"

        updated_items.append({
            "name": item["name"],
            "original_amount": amount,
            "eligible_amount": eligible,
            "deduction": round(amount - eligible, 2),
            "reason": reason
        })

    return updated_items



def adjudicate_claim(
    items,
    policy,
    age,
    sum_insured,
    actual_room_rent,
    is_icu=False,
    *,
    admission_date,
    discharge_date,
    discharge_summary="",
    network=None,
    diagnosis="",
    procedure="",
    first_policy_start=None,
    provisional=False
):

    if not items:
        raise ValueError("No billing items available")

    if any(item["amount"] < 0 for item in items):
        raise ValueError("Invalid billing amount")

    version = get_rule_version(admission_date)

    if provisional and discharge_date < admission_date and version == "2026":
        claim_type = "inpatient"
    else:
        claim_type = get_claim_type(admission_date, discharge_date, discharge_summary)

    clinical = f"{diagnosis} {procedure} {discharge_summary or ''}"
    rejection = coverage_reason(date.fromisoformat(admission_date), first_policy_start, clinical)

    if claim_type == "daycare":

        room_limit = None
        ratio = 1.0

    else:

        room_limit = get_room_limit(
            policy, sum_insured, is_icu
        )

        ratio = calculate_room_ratio(
            actual_room_rent, room_limit
        )

    line_items = apply_proportional_deduction(
        items, ratio
    )

    total_billed = sum(
        item["original_amount"] for item in line_items
    )

    eligible_amount = sum(
        item["eligible_amount"] for item in line_items
    )

    reasons = []
    before_limits = eligible_amount
    if rejection:
        eligible_amount = 0
        reasons.append(rejection)
    elif re.search(r"\bcataract\w*\b", clinical, re.I):
        eyes = 2 if re.search(r"\b(bilateral|both eyes)\b", clinical, re.I) else 1
        cap = CATARACT[policy.lower().strip()] * eyes
        eligible_amount = min(eligible_amount, cap)
        reasons.append(f"Cataract limit INR {cap} for {eyes} eye(s) (4.3)")

    base_rate = get_copay_rate(policy, age)

    copay_rate = get_versioned_copay(
        base_rate,
        admission_date,
        network
    )

    copay_amount = round(
        eligible_amount * copay_rate, 2
    )

    payable_amount = round(min(sum_insured, eligible_amount - copay_amount), 2)
    if eligible_amount - copay_amount > sum_insured:
        reasons.append("Sum insured ceiling (1.3)")
    reasons.append(f"{claim_type} under {version} rules, co-pay {copay_rate:.0%} (6.1"
                   + (" + M7)" if version == "2027" and not network else ")"))
    verdict = "reject" if not payable_amount else "partial" if payable_amount < round(total_billed, 2) else "approve"

    return {
        "policy": policy,
        "rule_version": version,
        "claim_type": claim_type,
        "network": network,
        "total_billed": round(total_billed, 2),
        "room_limit": room_limit,
        "room_ratio": ratio,
        "decision": verdict,
        "before_limits": round(before_limits, 2),
        "limit_deduction": round(before_limits - eligible_amount, 2),
        "eligible_amount": round(eligible_amount, 2),
        "base_copay_rate": base_rate,
        "copay_rate": copay_rate,
        "copay_amount": copay_amount,
        "total_deductions": round(
            total_billed - payable_amount, 2
        ),
        "payable_amount": payable_amount,
        "decision_reason": ". ".join(reasons),
        "line_items": line_items
    }

if __name__ == "__main__":

    import json

    from app.ocr import extract_text
    from app.billing import extract_line_items

    text = extract_text(
        "data/claims/CLM001/scan_01.pdf"
    )

    items = extract_line_items(text)

    # Known policy details for the CLM001 test
    result = adjudicate_claim(
        items=items,
        policy="Starr Smart Health",
        age=52,
        sum_insured=500000,
        actual_room_rent=5000,
        admission_date="2026-11-21",
        discharge_date="2026-11-27",
        network=True
    )

    print(json.dumps(result, indent=4))
