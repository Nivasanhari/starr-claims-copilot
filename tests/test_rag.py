import unittest
from unittest.mock import patch

from app.rag import cited_explanation
from tests.test_rules import decide


class TestCitations(unittest.TestCase):
    @patch("app.rag.ask_llm", return_value="99.9 and invented prose")
    @patch("app.rag.retrieve_policy", return_value=(
        "4.1 Room limit. 4.2 Proportional limit. 5.1 Gloves excluded. 6.1 Cost sharing."))
    def test_only_supplied_evidence(self, retrieve, ask):
        decision = decide(discharge_summary="Day care", admission_date="2027-01-01", network=False)
        result = cited_explanation(decision)
        self.assertIn("[M7]", result)
        self.assertIn("[6.1] Cost sharing.", result)
        self.assertIn("[5.1] Gloves excluded.", result)
        self.assertNotIn("invented", result)
        self.assertNotIn("99.9", result)
        self.assertNotIn("[M7]", cited_explanation(decide()))
