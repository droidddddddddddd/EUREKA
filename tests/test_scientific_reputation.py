import unittest
from scientific_reputation import reputation

class ReputationTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(reputation([]), dict(research=0, verification=0, discovery=0))

    def test_duplicate_and_revoked(self):
        record = dict(category="verification", canonical_target="M1",
                      independently_audited=True, revoked=False)
        self.assertEqual(reputation([record, record, dict(record, revoked=True)])["verification"], 20)

    def test_unverified_and_novelty(self):
        record = dict(category="discovery", canonical_target="M1",
                      independently_audited=True, revoked=False)
        self.assertEqual(reputation([record])["discovery"], 0)
        self.assertEqual(reputation([dict(record, novelty_confirmed=True)])["discovery"], 100)
        self.assertEqual(reputation([dict(record, novelty_confirmed=True, independently_audited=False)])["discovery"], 0)
