import unittest
from verification_registry import benchmark_report,novelty_review
from assessment import BENCHMARKS
class RegistryTests(unittest.TestCase):
    def test_known(self):
        for q in BENCHMARKS:
            r=benchmark_report(q)
            self.assertFalse(r["novelty_verified"])
            self.assertFalse(r["formal_proof_verified"])
        self.assertIsNone(benchmark_report("unknown"))
    def test_novelty(self):
        self.assertFalse(novelty_review('{"records":[]}')["novelty_verified"])
        self.assertFalse(novelty_review('{"records":[{}]}')["novelty_verified"])
