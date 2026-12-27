"""Small SOAP 1.1 adapter. Only an officer action may call submit_decision."""
import os
import threading
import time
from xml.etree import ElementTree as ET

import requests

ENDPOINT = "https://d1zpa9eaxy19y4.cloudfront.net/core"
SOAP = "http://schemas.xmlsoap.org/soap/envelope/"
CORE = "http://starrhealth.example/core/v1"
ET.register_namespace("soap", SOAP)
ET.register_namespace("core", CORE)


class CoreError(Exception):
    pass


def envelope(operation, fields):
    root = ET.Element(f"{{{SOAP}}}Envelope")
    body = ET.SubElement(root, f"{{{SOAP}}}Body")
    op = ET.SubElement(body, f"{{{CORE}}}{operation}")
    for key, value in fields.items():
        ET.SubElement(op, f"{{{CORE}}}{key}").text = str(value)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def parse_reply(response, operation):
    try:
        body = ET.fromstring(response.content).find(f"{{{SOAP}}}Body")
    except ET.ParseError:
        body = None
    if body is not None and len(body):
        payload = body[0]
        tag = payload.tag.split("}")[-1]
        if tag == "Fault":
            message = " ".join(payload.itertext())
            for code in ("SESSION_EXPIRED", "SYSTEM_BUSY", "POLICY_NOT_FOUND", "INVALID_REQUEST"):
                if code in message:
                    raise CoreError(code)
            raise CoreError("SOAP_FAULT")
        if response.ok and tag == operation + "Response":
            return {e.tag.split("}")[-1]: (e.text or "").strip()
                    for e in payload.iter() if not len(e)}
    if response.status_code in (429, 500, 502, 503, 504):
        raise CoreError("SYSTEM_BUSY")
    raise CoreError(f"INVALID_RESPONSE_{response.status_code}")


class SoapClient:
    def __init__(self):
        self.session = requests.Session()
        self.lock = threading.Lock()
        self.token = None
        self.calls = 0
        self.expires = 0

    def _send(self, operation, fields):
        response = self.session.post(
            ENDPOINT, data=envelope(operation, fields),
            headers={"Content-Type": "text/xml; charset=utf-8",
                     "SOAPAction": f'"{operation}"'},
            timeout=(5, 15), allow_redirects=False,
        )
        return parse_reply(response, operation)

    def _login(self):
        username, password = os.getenv("SOAP_USERNAME"), os.getenv("SOAP_PASSWORD")
        if not username or not password:
            raise CoreError("CREDENTIALS_MISSING")
        self.expires = time.monotonic() + 285
        self.token = self._send("Login", {"Username": username, "Password": password}).get("SessionToken")
        if not self.token:
            raise CoreError("NO_SESSION")
        self.calls = 0

    def _call(self, operation, **fields):
        with self.lock:
            for attempt in range(3):
                try:
                    if not self.token or self.calls >= 25 or time.monotonic() >= self.expires:
                        self._login()
                    self.calls += 1
                    return self._send(operation, {"SessionToken": self.token, **fields})
                except requests.RequestException as exc:
                    if attempt == 2:
                        raise CoreError("TRANSPORT_ERROR") from exc
                except CoreError as exc:
                    if str(exc) == "SESSION_EXPIRED":
                        self.token = None
                    elif str(exc) != "SYSTEM_BUSY":
                        raise
                    if attempt == 2:
                        raise
                time.sleep(0.5 * 2**attempt)

    def get_policy(self, number):
        data = self._call("GetPolicy", PolicyNumber=number)
        if data.get("PolicyNumber") != number:
            raise CoreError("POLICY_MISMATCH")
        return data

    def get_status(self, claim_id):
        return self._call("GetClaimStatus", ClaimId=claim_id)

    def submit_decision(self, policy_number, claim_id, decision, amount, remarks, request_id):
        if decision not in {"approve", "partial", "reject", "query"} or not request_id:
            raise ValueError("Invalid decision or request ID")
        self.get_policy(policy_number)
        return self._call("SubmitClaimDecision", ClaimId=claim_id, Decision=decision.upper(),
                          PayableAmount=f"{amount:.2f}", Remarks=remarks, RequestId=request_id)


core = SoapClient()
