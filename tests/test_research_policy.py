import unittest
from research_policy import followup_allowed
class ResearchPolicyTests(unittest.TestCase):
    def test_scope(self):
        q="How does the fourth moment vary with dimension?"
        self.assertTrue(followup_allowed(q,"Initial question"))
        self.assertFalse(followup_allowed(q,q))
        self.assertFalse(followup_allowed("Read https://example.com about matrix?",q))
        self.assertFalse(followup_allowed("Write a marketing campaign?",q))
