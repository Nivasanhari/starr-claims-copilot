import unittest
from unittest.mock import patch

from app.chat import answer


class TestClaimChat(unittest.TestCase):
    def setUp(self):
        self.detail = {
            "documents": [{"file_index": 0, "page": 1, "document_type": "discharge",
                           "extracted_data": {"admission_date": "2026-12-01",
                                              "diagnosis": "Cataract"}}],
            "billing_items": [
                {"name": "Attendant Charge", "amount": 1200, "file": 1, "page": 2},
                {"name": "Telephone charges", "amount": 250, "file": 1, "page": 3},
                {"name": "Telephone equipment", "amount": 999, "file": 1, "page": 4},
            ],
        }

    @patch("app.chat.provider", return_value="ollama")
    @patch("app.chat.ask_llm")
    def test_direct_lookup_and_absence_bypass_model(self, ask, provider):
        cases = [
            ("How much were the attendant charges?", "INR 1200.00", 1, 2),
            ("Attendant charge?", "INR 1200.00", 1, 2),
            ("What was the phone charge?", "INR 250.00", 1, 3),
            ("Were telephone charges INR 1,200.00?", "INR 250.00", 1, 3),
            ("When was the patient admitted?", "2026-12-01", 0, 1),
        ]
        for question, value, file, page in cases:
            with self.subTest(question=question):
                result = answer(self.detail, question)
                self.assertIn("Deterministic lookup", result["answer"])
                self.assertIn(value, result["answer"])
                self.assertEqual([(s["file"], s["page"]) for s in result["sources"]],
                                 [(file, page)])
                if "1,200" in question:
                    self.assertNotIn("1200", result["answer"])
        for question in ("Diet charges?", "How much was charged for diet?",
                         "Were diet charges INR 250?"):
            with self.subTest(question=question):
                result = answer(self.detail, question)
                self.assertEqual(result["answer"], "Diet was not found in extracted data.")
                self.assertEqual(result["sources"], [])
        ask.assert_not_called()

    @patch("app.chat.provider", return_value="ollama")
    @patch("app.chat.ask_llm", return_value="1, 0")
    def test_complex_question_can_use_model_ranking(self, ask, provider):
        result = answer(self.detail, "Compare attendant and telephone charges")
        self.assertIn("Model-assisted evidence ranking", result["answer"])
        ask.assert_called_once()
