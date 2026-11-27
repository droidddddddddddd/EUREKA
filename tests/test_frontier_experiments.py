import unittest
from frontier_experiments import collatz,goldbach,report
class FrontierExperiments(unittest.TestCase):
    def test_collatz(self):
        r=collatz(1)
        self.assertEqual(r["certified_classes"],1)
        self.assertEqual(r["unresolved_classes"],1)
        self.assertEqual(collatz(),collatz())
    def test_goldbach(self):
        r=goldbach(100)
        self.assertEqual(r["witnesses_found"],49)
        self.assertEqual(r["counterexamples"],[])
        self.assertFalse(report("Goldbach conjecture: test")["formal_proof"])
    def test_scope(self):
        self.assertIsNone(report("Unknown problem"))
