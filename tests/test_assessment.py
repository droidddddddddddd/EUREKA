import unittest,json
from assessment import assess
from engine import BENCHMARK_QUESTION
class AssessmentTests(unittest.TestCase):
    def body(self,value):
        return json.dumps({"hypothesis":"moment identity","method":"rational calculation","evidence":json.dumps({"kind":"sphere_fourth_moment","dimension":64,"fourth_moment":value}),"limitations":"finite dimension"})
    def test_match(self):
        r=assess(self.body("32/11"),BENCHMARK_QUESTION)
        self.assertEqual(r["classification"],"benchmark_value_matches")
        self.assertFalse(r["scientifically_verified"])
    def test_mismatch(self):
        self.assertEqual(assess(self.body("3"),BENCHMARK_QUESTION)["classification"],"benchmark_value_mismatch")
    def test_scope(self):
        self.assertEqual(assess(self.body("32/11"),"Unrelated question")["classification"],"manual_review_required")
