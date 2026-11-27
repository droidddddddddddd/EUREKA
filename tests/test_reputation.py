import unittest,json
from reputation import benchmark_reliability
def report(d,passed=True):
    return ("mission",json.dumps({"independent_assessment":{"checks":[{"name":"exact_fourth_moment","dimension":d,"passed":passed}]}}))
class ReputationTests(unittest.TestCase):
    def test_duplicates(self):
        r=benchmark_reliability([report(64)]*20)
        self.assertEqual(r["assessed_cases"],1)
        self.assertIsNone(r["benchmark_reliability"])
    def test_threshold(self):
        r=benchmark_reliability([report(d) for d in range(2,7)])
        self.assertEqual(r["assessed_cases"],5)
        self.assertGreater(r["benchmark_reliability"],0)
        self.assertLess(r["benchmark_reliability"],100)
        self.assertIsNone(r["scientific_reputation"])
    def test_conflict(self):
        self.assertEqual(benchmark_reliability([report(64),report(64,False)])["matching_cases"],0)
