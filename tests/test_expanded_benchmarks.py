import json,unittest
from assessment import assess,BENCHMARKS
class ExpandedBenchmarks(unittest.TestCase):
    def test_all(self):
        answers={"gcd":"6","determinant":"26","binomial":"7/32","sum_squares":"338350","spanning_trees":"1296"}
        for question,kind in BENCHMARKS.items():
            with self.subTest(kind=kind):
                body={"hypothesis":"known identity","method":"exact arithmetic","limitations":"benchmark only"}
                for value,expected in [(answers[kind],"benchmark_value_matches"),("0","benchmark_value_mismatch")]:
                    body["evidence"]=json.dumps({"kind":kind,"value":value})
                    result=assess(json.dumps(body),question)
                    self.assertEqual(result["classification"],expected)
                    self.assertFalse(result["scientifically_verified"])
