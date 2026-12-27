import os
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api import app
from app.soap_client import CoreError
from tests.test_jobs import BILL, META, SUMMARY, pdf


class TestWorkbench(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.dict(os.environ, CLAIMS_DIR=tmp.name,
                                     OFFICER_USERS='{"tester":"test-only"}', ENABLE_SOAP_WRITES="0"))
        self.enterContext(patch("app.jobs.core.get_policy", return_value=META))
        self.pdf = pdf(BILL, SUMMARY)
        self.client = self.enterContext(TestClient(app))

    def test_existing_routes(self):
        c = self.client
        self.assertEqual(c.get("/health").json()["status"], "healthy")
        self.assertEqual(c.post("/claims", json={}).status_code, 422)
        self.assertEqual(c.post("/claims", json={"patient_name": "A", "network": True,
                                                "total_billed": 3}).status_code, 200)
        self.assertEqual(c.post("/claims/upload", files={"files": ("x.pdf", b"x")}).status_code, 422)
        files = {"files": ("scan.pdf", self.pdf)}
        self.assertEqual(c.post("/claims/upload", files=files).json()["total_documents"], 1)
        data = dict(policy="Starr Smart Health", age=40, sum_insured=500000, actual_room_rent=10000,
                    network="true", first_policy_start="2021-01-01")
        with patch("app.pipeline.cited_explanation", return_value="Clause 4.3"):
            result = c.post("/claims/adjudicate", data=data, files=files).json()
            self.assertEqual(result["decision"]["decision"], "approve")
            self.assertIn("4.3", result["rag"]["explanation"])

    def test_review_and_sync(self):
        c = self.client
        self.assertEqual(c.get("/officer").status_code, 401)
        c.auth = ("tester", "test-only")
        self.assertIn("Claim queue", c.get("/officer").text)
        form = dict(claim_id="A", policy_number="P", network="true")
        files = {"files": ("scan.pdf", self.pdf)}
        self.assertEqual(c.post("/officer/jobs", data=form, files=files).status_code, 403)
        c.headers.update({"X-Officer-Action": "1"})
        res = c.post("/officer/jobs", data=form, files=files)
        self.assertEqual(res.status_code, 200, res.text)
        url = "/officer/jobs/" + res.json()["id"]
        for _ in range(100):
            if c.get(url).status_code == 200:
                break
            time.sleep(.03)
        self.assertEqual(c.get(url).json()["result"]["decision"], "approve")
        self.assertTrue(c.get(url + "/pages/0/2").content.startswith(b"\x89PNG"))
        self.assertEqual(c.get(url + "/pages/0/3").status_code, 404)
        with patch("app.chat.ask_llm", return_value="0, 8. Injected answer"):
            result = c.post(url + "/chat", json={"question": "Which diagnosis and procedure?"}).json()
            self.assertEqual(result["sources"][0]["page"], 2)
            self.assertNotIn("Injected", str(result))
        result = c.post(url + "/chat", json={"question": "pharmacy?"}).json()
        self.assertIn("2000.00", result["sources"][0]["text"])
        self.assertFalse(c.post(url + "/chat", json={"question": "unrelated?"}).json()["sources"])
        body = dict(verdict="query", amount=0, reason=" ")
        self.assertEqual(c.post(url + "/decision", json=body).status_code, 422)
        body["reason"] = "Verify originals"
        self.assertEqual(c.post(url + "/decision", json=body).json()["status"], "overridden")
        self.assertEqual(c.post(url + "/decision", json=body).status_code, 409)
        self.assertEqual(c.post(url + "/sync").status_code, 403)
        with patch.dict(os.environ, ENABLE_SOAP_WRITES="1"), \
                patch("app.workbench.core.submit_decision", side_effect=[
                    CoreError("TRANSPORT_ERROR"), {"ReferenceNumber": "R"}]) as submit, \
                patch("app.workbench.core.get_status", side_effect=[
                    dict(ReferenceNumber="X", PayableAmount=0, Status="QUERY"),
                    dict(ReferenceNumber="R", PayableAmount=0, Status="QUERY")]):
            for expected in ("pending", "mismatch", "matched", "matched"):
                self.assertEqual(c.post(url + "/sync").json()["status"], expected)
            self.assertEqual(submit.call_count, 2)
            self.assertEqual(submit.call_args_list[0], submit.call_args_list[1])
        detail = c.get(url).json()
        self.assertEqual(detail["decision"]["officer"], "tester")
        self.assertIn("overridden", [event["action"] for event in detail["audit"]])
        self.assertEqual(c.get("/officer/jobs").json()["metrics"]["reviewed"], 1)
