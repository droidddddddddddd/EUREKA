import unittest
from research_followups import propose,QUESTION
from frontier_experiments import report
class Followups(unittest.TestCase):
    def test_bounded(self):
        self.assertEqual(propose("Collatz conjecture: test",{"steps":12,"unresolved_classes":794}),QUESTION)
        r=report(QUESTION)
        self.assertEqual(r["modulus"],65536)
        self.assertEqual(r["certified_classes"]+r["unresolved_classes"],65536)
        self.assertFalse(r["formal_proof"])
        self.assertIsNone(propose(QUESTION,r))
