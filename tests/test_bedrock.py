"""No Bedrock endpoint or real token is used in this suite."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import llm
from app.chat import answer
from app.pipeline import explain_decision
from tests.test_rules import decide


class TestBedrock(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.token = Path(folder) / "token"
        self.enterContext(patch.object(llm, "TOKEN_PATH", self.token))
        self.enterContext(patch.dict(os.environ, LLM_PROVIDER="bedrock",
                                     BEDROCK_ACCESS_VERIFIED="1", BEDROCK_CREDITS_VERIFIED="1"))
        self.session = self.enterContext(patch("app.llm.requests.Session"))
        self.post = self.session.return_value.__enter__.return_value.post
        self.post.return_value.status_code = 200
        self.post.return_value.json.return_value = {
            "stopReason": "end_turn",
            "output": {"message": {"content": [{"text": "6.1, 5.1"}]}}}
        self.enterContext(patch("app.rag.retrieve_policy", return_value=(
            "3.1 Waiting period. 4.1 Room. 4.2 Proportion. 5.1 Gloves. 6.1 Co-pay.")))

    def test_independent_checks_and_missing_key(self):
        with self.assertRaises(llm.ModelUnavailable):
            llm.ask_llm("test")
        self.token.write_text("test-only")
        for flag in ("BEDROCK_ACCESS_VERIFIED", "BEDROCK_CREDITS_VERIFIED"):
            with patch.dict(os.environ, {flag: "0"}):
                result = explain_decision(decide())
                self.assertEqual(result["status"], "policy_only")
                self.assertIn("[5.1]", result["explanation"])
        self.session.assert_not_called()

    def test_india_converse_only_and_no_claim_text(self):
        self.token.write_text("test-only")
        decision = decide()
        decision["decision_reason"] += " Private string"
        result = explain_decision(decision)
        self.assertEqual(result["model"], "in.anthropic.claude-haiku-5-5")
        self.assertEqual(result["status"], "completed")
        self.assertEqual(self.post.call_args.args[0],
                         "https://bedrock-runtime.ap-south-1.amazonaws.com/model/"
                         "in.anthropic.claude-haiku-5-5/converse")
        options = self.post.call_args.kwargs
        self.assertEqual(options["headers"]["Authorization"], "Bearer test-only")
        self.assertFalse(options["allow_redirects"])
        self.assertEqual(options["json"]["inferenceConfig"]["maxTokens"], 96)
        self.assertNotIn("Private string", str(options["json"]))
        self.assertNotIn("Waiting period", str(options["json"]))
        self.assertIn("5.1 Gloves", str(options["json"]))

    def test_denial_and_busy_fall_back_without_retry(self):
        self.token.write_text("test-only")
        self.post.return_value.status_code = 403
        result = explain_decision(decide())
        self.assertIsNone(result["model"])
        self.assertIn("[6.1]", result["explanation"])
        with llm.INFERENCE_SLOT:
            self.assertEqual(explain_decision(decide())["status"], "policy_only")
        self.post.assert_called_once()

    def test_chat_never_sends_officer_text_to_bedrock(self):
        self.token.write_text("test-only")
        detail = {"documents": [], "billing_items": [
            dict(name=name, amount=100, file=0, page=1) for name in ("Room rent", "Room charges")]}
        sources = answer(detail, "Room charges for private name")["sources"]
        self.assertEqual(len(sources), 2)
        self.session.assert_not_called()

    def test_partial_or_invalid_response_keeps_citations(self):
        self.token.write_text("test-only")
        for reply in ({"stopReason": "max_tokens"}, {"stopReason": "guardrail_intervened"},
                      {"stopReason": "end_turn", "output": {}},
                      {"stopReason": "end_turn", "output": {"message": {"content": []}}}):
            with self.subTest(reply=reply):
                self.post.return_value.json.return_value = reply
                result = explain_decision(decide())
                self.assertEqual(result["status"], "policy_only")
                self.assertIn("[5.1]", result["explanation"])

    def test_default_needs_no_local_model_and_observes_token_rotation(self):
        with patch.dict(os.environ, clear=True):
            self.assertEqual(llm.provider(), "bedrock")
            self.assertEqual(explain_decision(decide())["status"], "policy_only")
            self.session.assert_not_called()
        for token in ("first-test-token", "replacement-test-token"):
            self.token.write_text(token)
            self.assertEqual(explain_decision(decide())["status"], "completed")
            self.assertEqual(self.post.call_args.kwargs["headers"]["Authorization"], "Bearer " + token)
