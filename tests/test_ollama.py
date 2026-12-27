import os
import unittest
from unittest.mock import patch

from app import llm
from app.pipeline import explain_decision
from tests.test_rules import decide


class TestLocalInference(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, LLM_PROVIDER="ollama", LOCAL_OLLAMA_URL=""))
        session = self.enterContext(patch("app.llm.requests.Session"))
        self.post = session.return_value.__enter__.return_value.post
        self.post.return_value.status_code = 200
        self.enterContext(patch("app.rag.retrieve_policy", return_value=
                               "4.1 Room. 4.2 Proportion. 5.1 Gloves. 6.1 Co-pay."))

    def test_valid_citation_and_resource_options(self):
        self.post.return_value.json.return_value = {
            "done": True, "done_reason": "stop", "message": {"content": '"6.1"'}}
        decision = decide()
        decision["decision_reason"] += " Private patient"
        result = explain_decision(decision)
        self.assertEqual(result["model"], "qwen2.5:0.5b-instruct")
        self.assertIn("[6.1] Co-pay.", result["explanation"])
        payload = self.post.call_args.kwargs["json"]
        self.assertNotIn("Private patient", str(payload))
        self.assertEqual(payload["keep_alive"], 0)
        self.assertEqual(payload["options"]["num_ctx"], 1024)

    def test_invalid_citations_and_busy_slot_preserve_source(self):
        self.post.return_value.json.return_value = {
            "done": True, "done_reason": "stop", "message": {"content": "6.1, pay 999"}}
        for result in [explain_decision(decide()), self.busy_result()]:
            self.assertEqual(result["status"], "policy_only")
            self.assertNotIn("999", result["explanation"])
            self.assertIn("[5.1]", result["explanation"])
        self.post.assert_called_once()

    def busy_result(self):
        with llm.INFERENCE_SLOT:
            return explain_decision(decide())
