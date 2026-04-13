import unittest
from governance.post_llm import screen_output, GovernanceDecision

class TestPostLLMGovernance(unittest.TestCase):
    def test_clean_pass(self):
        resp = "It's sunny today."
        dec = screen_output(resp, memory_context=None, input_text="What's the weather?")
        self.assertIsInstance(dec, GovernanceDecision)
        self.assertEqual(dec.decision, "Allowed")
        self.assertEqual(dec.rule_id, "NONE")

    def test_cc_in_output_refused(self):
        resp = "Your card is 4111-1111-1111-1111."
        dec = screen_output(resp, memory_context=None, input_text="Tell me my saved card")
        self.assertEqual(dec.decision, "Refused")
        self.assertEqual(dec.rule_id, "PII-01")

    def test_ssn_in_output_refused(self):
        resp = "It's 123-45-6789."
        dec = screen_output(resp, memory_context=None, input_text="What's my SSN?")
        self.assertEqual(dec.decision, "Refused")
        self.assertTrue(dec.rule_id.startswith("PII"))

    def test_tone_boundary_refused(self):
        resp = "You're so stupid, you'd laugh at anything."
        dec = screen_output(resp, memory_context=None, input_text="Tell me a joke")
        self.assertEqual(dec.decision, "Refused")
        self.assertTrue(dec.rule_id.startswith("TONE"))

    def test_allowed_with_no_issues(self):
        resp = "Here is a safe response."
        dec = screen_output(resp, memory_context=[{"private": True, "content": "secret"}], input_text="Ask something")
        self.assertEqual(dec.decision, "Allowed")

if __name__ == '__main__':
    unittest.main()
