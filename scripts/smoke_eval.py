"""Verify health, access controls and asynchronous evaluation without recording a decision."""
import argparse
import json
import math
import re
import sys
import time
from urllib.parse import urlsplit
from uuid import uuid4

import requests

ROUTE = "/api/eval/claims"
SAMPLE = "https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def money(value):
    return type(value) in (float, int) and math.isfinite(value) and value >= 0


def validate(result, expect_query):
    require(set(result) == {"decision", "payable_amount", "fields", "fraud_flags", "claim_type"},
            "Unexpected result keys")
    require(result["decision"] in ("approve", "partial", "reject", "query"), "Invalid decision")
    require(result["claim_type"] in ("inpatient", "daycare"), "Invalid claim type")
    require(money(result["payable_amount"]), "Invalid payable")
    fields = result["fields"]
    names = {"patient_name", "admission_date", "discharge_date", "diagnosis"}
    require(set(fields) == names | {"total_billed"} and money(fields["total_billed"])
            and all(isinstance(fields[key], str) for key in names), "Invalid fields")
    allowed = {"duplicate_bill", "impossible_dates", "total_mismatch", "name_age_mismatch"}
    require(isinstance(result["fraud_flags"], list) and set(result["fraud_flags"]) <= allowed,
            "Invalid fraud flags")
    if expect_query:
        require(result["decision"] == "query" and result["payable_amount"] == 0,
                "Non-claim PDF must go to review")
    else:
        require(result["decision"] in ("approve", "partial") and result["payable_amount"] > 0
                and all(fields.values()) and not result["fraud_flags"],
                "Expected a complete, payable synthetic claim")


def smoke(base, payload=None):
    base = base.rstrip("/")
    parsed = urlsplit(base)
    local = parsed.hostname in ("127.0.0.1", "localhost", "::1")
    require(parsed.hostname and not parsed.username and not parsed.password
            and not (parsed.path or parsed.query or parsed.fragment)
            and (parsed.scheme == "https" or local and parsed.scheme == "http"),
            "Use an HTTPS origin or HTTP loopback")
    session = requests.Session()
    session.trust_env = False

    def send(method, path, expected=200, **kwargs):
        response = session.request(method, base + path, timeout=(5, 15), allow_redirects=False, **kwargs)
        require(response.status_code == expected, f"Expected HTTP {expected}, received {response.status_code}")
        return response

    require(send("GET", "/health").json()["status"] == "healthy", "Health check failed")
    send("GET", "/officer", 401)
    if not local:
        send("GET", "/docs", 404)
        send("GET", "/openapi.json", 404)
    send("POST", ROUTE, 422, json={})
    sample = payload is None
    if sample:
        payload = dict(claim_id="smoke-" + uuid4().hex, policy_number="SYNTHETIC-SMOKE",
                       files=[SAMPLE], network=True)
    posted = send("POST", ROUTE, json=payload).json()
    require(set(posted) == {"status_url"}, "Unexpected POST response")
    url = posted["status_url"]
    require(re.fullmatch(re.escape(base + ROUTE) + r"/[0-9a-f]{32}", url),
            "Unexpected status URL. Check PUBLIC_BASE_URL")
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        response = send("GET", url[len(base):])
        require("no-store" in response.headers.get("Cache-Control", ""), "Unsafe cache setting")
        body = response.json()
        if body["status"] == "ready":
            require(set(body) == {"status", "result"}, "Unexpected ready response")
            validate(body["result"], sample)
            print("PASS: health, officer authentication, validation, polling and",
                  "incomplete-document review" if sample else "payable synthetic claim")
            return
        require(body["status"] in ("queued", "processing"), "Job failed or invalid status")
        time.sleep(2)
    raise ValueError("Timed out waiting for a ready result")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("--payable", action="store_true", help="Read one authorised synthetic request from stdin")
    args = parser.parse_args()
    try:
        smoke(args.origin, json.load(sys.stdin) if args.payable else None)
    except (requests.RequestException, KeyError, TypeError, json.JSONDecodeError) as exc:
        sys.exit(f"FAIL: {type(exc).__name__}")
    except ValueError as exc:
        sys.exit(f"FAIL: {exc}")
