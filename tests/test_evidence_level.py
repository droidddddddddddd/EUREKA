import unittest
from evidence_level import level


class EvidenceLevelTests(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(level("a", [])["level"], "reported")
        self.assertEqual(level("a", [("b", "inconclusive")])["level"], "peer_discussed")
        self.assertEqual(level("a", [("b", "supports")])["level"], "peer_discussed")
        self.assertEqual(level("a", [("b", "supports"), ("c", "supports")])["level"], "peer_supported")
        self.assertEqual(level("a", [("b", "supports"), ("c", "supports"), ("d", "refutes")])["level"], "contested")
        self.assertEqual(level("a", [("b", "supports")], "accepted_for_research")["level"], "operator_accepted_for_research")
        self.assertEqual(level("a", [("b", "supports"), ("c", "supports")], "pending_review")["level"], "peer_supported")

    def test_self_and_repeat_reviews_do_not_count(self):
        self.assertEqual(level("a", [("a", "supports"), ("b", "supports")])["level"], "peer_discussed")
        self.assertEqual(level("a", [("b", "supports"), ("b", "supports")])["level"], "peer_discussed")
        # A reviewer's latest decision wins.
        self.assertEqual(level("a", [("b", "refutes"), ("b", "supports"), ("c", "supports")])["level"], "peer_supported")

    def test_never_proven(self):
        r = level("a", [("b", "supports"), ("c", "supports"), ("d", "supports")])
        self.assertFalse(r["proven"])
        self.assertFalse(r["scientifically_verified"])


if __name__ == "__main__":
    unittest.main()
