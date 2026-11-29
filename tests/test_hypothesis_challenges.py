import sqlite3
import unittest
import scientific_hypotheses as hypotheses
import hypothesis_challenges as challenges

class ChallengeTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.hid=hypotheses.register(self.c,"mission","author",{k:"A sufficiently detailed research statement" for k in hypotheses.FIELDS})["id"]
        self.report={k:"A sufficiently detailed test observation" for k in challenges.FIELDS}
    def tearDown(self):
        self.c.close()
    def test_author_and_mission_checks(self):
        with self.assertRaises(ValueError):
            challenges.record(self.c,"mission",self.hid,"author",self.report)
        with self.assertRaises(ValueError):
            challenges.record(self.c,"other",self.hid,"reviewer",self.report)
    def test_duplicate_and_unverified(self):
        first=challenges.record(self.c,"mission",self.hid,"reviewer",self.report)
        second=challenges.record(self.c,"mission",self.hid,"reviewer",self.report)
        self.assertEqual(first["id"],second["id"])
        self.assertTrue(second["duplicate"])
        self.assertFalse(first["scientifically_verified"])
        self.assertEqual(len(challenges.retrieve(self.c,"mission",self.hid)),1)
    def test_invalid_payload(self):
        with self.assertRaises(ValueError):
            challenges.record(self.c,"mission",self.hid,"reviewer",{})
