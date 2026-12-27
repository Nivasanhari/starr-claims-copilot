import unittest
from unittest.mock import Mock, patch
from app.soap_client import SoapClient, CoreError, SOAP, CORE


def reply(op, fields, status=200):
    content = f'<s:Envelope xmlns:s="{SOAP}"><s:Body><{op} xmlns="{CORE}">{fields}</{op}></s:Body></s:Envelope>'
    return Mock(status_code=status, ok=status == 200, content=content.encode())


@patch.dict("os.environ", SOAP_USERNAME="test", SOAP_PASSWORD="dummy")
@patch("app.soap_client.time.sleep")
class TestCore(unittest.TestCase):
    def setUp(self):
        self.client = SoapClient()
        self.post = self.client.session.post = Mock()
        self.login = reply("LoginResponse", "<SessionToken>one</SessionToken>")
        self.policy = reply("GetPolicyResponse", "<PolicyNumber>P</PolicyNumber>")

    def test_submit_reuses_id_and_refreshes(self, sleep):
        self.post.side_effect = [
            self.login, self.policy, reply("Fault", "SESSION_EXPIRED", 500),
            self.login, reply("Fault", "SYSTEM_BUSY", 500),
            reply("SubmitClaimDecisionResponse", "<ReferenceNumber>R</ReferenceNumber>"),
        ]
        result = self.client.submit_decision("P", "C", "partial", 5, "A & B", "stable")
        self.assertEqual(result["ReferenceNumber"], "R")
        submissions = [c.kwargs["data"] for c in self.post.call_args_list
                       if "SubmitClaimDecision" in c.kwargs["headers"]["SOAPAction"]]
        self.assertEqual(len(submissions), 3)
        for body in submissions:
            self.assertIn(b">stable<", body)
            self.assertIn(b"A &amp; B", body)

    def test_policy_fault_prevents_submit(self, sleep):
        self.post.side_effect = [self.login, reply("Fault", "POLICY_NOT_FOUND", 500)]
        with self.assertRaisesRegex(CoreError, "POLICY_NOT_FOUND"):
            self.client.submit_decision("P", "C", "query", 0, "check", "uuid")
        self.assertEqual(self.post.call_count, 2)

    def test_session_limit(self, sleep):
        self.post.side_effect = [self.login, self.policy, self.login, self.policy]
        self.client.get_policy("P")
        self.client.calls = 25
        self.client.get_policy("P")
        self.assertEqual(self.post.call_count, 4)
