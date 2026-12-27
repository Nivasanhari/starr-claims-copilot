import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf
from fastapi.testclient import TestClient

from app import store
from app.api import app
from app.downloads import destination, download, save_document
from app.fraud import detect_fraud
from app.extractor import extract_claim
from app.billing import extract_line_items
from app.ocr import recognize
from PIL import Image
from app.jobs import run_one
from app.pipeline import process_documents, evaluator_result
from app.rules import policy_terms

META = dict(Plan="SMART", Age="40", SumInsured="500000", PolicyNumber="P",
            MemberName="Test User", FirstPolicyStartDate="2020-01-01")
BILL = """FINAL BILL
Patient: Test User
Age / Sex: 40/F
Policy No: P
Bill No: T/10
Room: Single room @ Rs 10000/day x 1
Room rent 10,000.00
Pharmacy 2,000.00
TOTAL 12,000.00"""
SUMMARY = """DISCHARGE SUMMARY
Name: Test User
Age: 40 years
Date of admission: 2027-01-01
Date of discharge: 2027-01-01
Diagnosis: Cataract (H25.9)"""


def pdf(*pages):
    with pymupdf.open() as doc:
        for text in pages:
            doc.new_page().insert_text((40, 40), text)
        return doc.tobytes()


class TestJobs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        env = patch.dict(os.environ, CLAIMS_DIR=folder.name, ENABLE_EVAL="true", PUBLIC_BASE_URL="")
        env.start()
        self.addCleanup(env.stop)
        self.payload = dict(claim_id="C1", policy_number="P", files=["https://example.org/scan"], network=False)
        self.content = pdf(BILL, SUMMARY)

    def test_eval_and_duplicate(self):
        with patch("app.downloads.download", return_value=self.content), \
                patch("app.jobs.core.get_policy", return_value=META), TestClient(app) as client:
            for claim in ("C1", "C1", "C2"):
                response = client.post("/api/eval/claims", json={**self.payload, "claim_id": claim})
                self.assertEqual(response.status_code, 200, response.text)
                url = response.json()["status_url"]
                for _ in range(100):
                    body = client.get(url).json()
                    if body["status"] not in ("queued", "processing"):
                        break
                    time.sleep(.03)
                self.assertEqual(body["status"], "ready")
                self.assertEqual(body["result"], dict(
                    decision="query" if claim == "C2" else "partial",
                    payable_amount=10200, claim_type="daycare",
                    fields=dict(patient_name="Test User", admission_date="2027-01-01",
                                discharge_date="2027-01-01", diagnosis="Cataract", total_billed=12000),
                    fraud_flags=["duplicate_bill"] if claim == "C2" else []))
            with patch.dict(os.environ, ENABLE_EVAL="0"):
                self.assertEqual(client.get(url).status_code, 404)
                self.assertEqual(client.post("/api/eval/claims", json=self.payload).status_code, 404)

    def test_missing_evidence(self):
        path = self.folder / "bill.pdf"
        path.write_bytes(pdf(BILL))
        detail = process_documents([(path, path.name)], policy_terms(META, True), explain=False)
        self.assertEqual(evaluator_result(detail)["decision"], "query")
        self.assertEqual(detail["claim"]["source_pages"]["total_billed"]["page"], 1)

    def test_malformed_age_token(self):
        self.assertIsNone(extract_claim("Age / Sex: 36./ F.")["age"])
        self.assertEqual(extract_claim("Age / Sex: 36/F")["age"], 36)
        self.assertEqual(extract_claim("Age: 36 years")["age"], 36)

    @patch.dict(os.environ, OCR_RECHECK_BILLS="1")
    @patch("app.ocr.pytesseract.image_to_string")
    def test_bill_recheck_preserves_evidence(self, ocr):
        scan = Image.new("RGB", (20, 20))
        incomplete = "FINAL BILL\nRoom rent 800.00\nTOTAL 1,000.00"
        full = incomplete.replace("TOTAL", "Pharmacy 200.00\nTOTAL")
        for candidate in (full, full.replace("800.00", "900.00").replace("200.00", "100.00"),
                          full.replace("1,000", "1,100"), full.replace("200.00", "100.00")):
            ocr.side_effect = [incomplete, candidate]
            self.assertEqual(recognize(scan), full if candidate == full else incomplete)
        self.assertEqual(extract_line_items("OT charges 1, 500. 00")[0]["amount"], 1500)
        self.assertEqual(extract_claim("Diagnosis: ‘ Example (BQ2.1)")["diagnosis"], "Example")

    def test_fraud_flags(self):
        flags = detect_fraud(dict(admission_date="2027-01-10", discharge_date="2027-01-05", total_billed=100),
                             [dict(amount=50)], [dict(document_type="bill", age=30)], dict(age=42))
        self.assertEqual(set(flags), {"total_mismatch", "name_age_mismatch", "impossible_dates"})

    def test_download_guards(self):
        for url in ("file:///x", "http://localhost:81/", "https://user@remote/", "http://127.1/",
                    "http://[::1]/", "http://169.254.169.254/", "http://10.1.2.3/", "http://[::ffff:127.0.0.1]/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                destination(url)
        with self.assertRaises(ValueError):
            save_document(self.folder, 1, b"<html>", 99)
        with self.assertRaises(ValueError):
            save_document(self.folder, 1, self.content, 3)
        with patch("app.downloads.urllib3.HTTPSConnectionPool") as pool:
            response = pool.return_value.urlopen.return_value.__enter__.return_value
            response.status = 302
            with self.assertRaises(ValueError):
                download("https://8.8.8.8/path", 80)
            response.status, response.headers = 200, {}
            response.read1.side_effect = [b"abc", b"xyz", b""]
            with self.assertRaises(ValueError):
                download("https://8.8.8.8/path", 4)

    def test_restart_and_retry(self):
        store.initialize()
        job = store.enqueue("C", "P", True, ["https://example.org/scan"])
        with store.database() as db:
            db.execute("UPDATE jobs SET status='processing'")
        store.initialize()
        with patch("app.jobs.time.sleep"), patch("app.jobs.process_job", side_effect=[OSError(), ValueError()]):
            run_one()
            self.assertEqual(store.get_job(job)["status"], "queued")
            run_one()
            self.assertEqual(store.get_job(job)["status"], "failed")
            self.assertIsNone(store.get_job(job)["urls"])

    def test_mixed_dns_and_tls_pinning(self):
        public = (2, 1, 6, "", ("8.8.8.8", 443))
        private = (2, 1, 6, "", ("10.2.3.4", 443))
        with patch("app.downloads.socket.getaddrinfo", return_value=[public, private]):
            with self.assertRaises(ValueError):
                destination("https://example.org/test")
        with patch("app.downloads.socket.getaddrinfo", return_value=[public]) as resolve, \
                patch("app.downloads.urllib3.HTTPSConnectionPool") as pool:
            request = pool.return_value.urlopen
            response = request.return_value.__enter__.return_value
            response.status, response.headers = 200, {}
            response.read1.side_effect = [b"%PDF-", b""]
            self.assertEqual(download("https://example.org/doc?x=1", 80), b"%PDF-")
            resolve.assert_called_once()
            self.assertEqual(pool.call_args.args[0], "8.8.8.8")
            self.assertEqual(pool.call_args.kwargs["assert_hostname"], "example.org")
            self.assertEqual(pool.call_args.kwargs["server_hostname"], "example.org")
            self.assertFalse(request.call_args.kwargs["redirect"])

    def test_duplicate_bill_within_claim(self):
        path = self.folder / "claim.pdf"
        path.write_bytes(pdf(BILL, SUMMARY))

        detail = process_documents(
            [
                (path, "original.pdf"),
                (path, "duplicate.pdf")
            ],
            policy_terms(META, True),
            explain=False
        )

        result = evaluator_result(detail)

        self.assertIn(
            "duplicate_bill",
            result["fraud_flags"]
        )

        self.assertEqual(result["decision"], "query")

        self.assertEqual(
            sum(item["amount"] for item in detail["billing_items"]),
            12000
        )    
