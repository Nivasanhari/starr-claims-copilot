
from datetime import date
import re


EFFECTIVE_DATE = date(2027, 1, 1)


def get_rule_version(admission_date):

    admission = date.fromisoformat(admission_date)

    if admission >= EFFECTIVE_DATE:
        return "2027"

    return "2026"


def get_claim_type(
    admission_date,
    discharge_date,
    discharge_summary=""
):

    admission = date.fromisoformat(admission_date)
    discharge = date.fromisoformat(discharge_date)

    if discharge < admission:
        raise ValueError("Invalid hospitalisation dates")

    if get_rule_version(admission_date) == "2026":
        return "inpatient"

    summary = discharge_summary or ""

    if re.search(
        r"\bday[\s-]+care\b",
        summary,
        re.IGNORECASE
    ):
        return "daycare"

    if admission == discharge:
        return "daycare"

    return "inpatient"


def get_versioned_copay(
    base_rate,
    admission_date,
    network
):

    if get_rule_version(admission_date) == "2026":
        return base_rate

    if not isinstance(network, bool):
        raise ValueError("Hospital network status unknown")

    additional = 0.0 if network else 0.15

    return round(
        min(base_rate + additional, 0.30), 2
    )
