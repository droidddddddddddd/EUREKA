import unittest
from engine import approved_benchmark, BENCHMARK_QUESTION, symbolic_audit, exact_counterexample_audit, validate_dot_product
class VerificationTests(unittest.TestCase):
    def test_scope(self):
        self.assertTrue(approved_benchmark(BENCHMARK_QUESTION))
        self.assertFalse(approved_benchmark("Prove every dot product is zero"))
    def test_symbolic(self):
        r=symbolic_audit()
        self.assertTrue(r["identity_check"])
        self.assertTrue(r["positive_gap"])
        self.assertEqual(r["limit"],"3")
    def test_counterexample(self):
        self.assertTrue(all(x["exact_normality_refuted"] for x in exact_counterexample_audit()["cases"]))
    def test_replication(self):
        self.assertTrue(validate_dot_product()["checks_passed"])
