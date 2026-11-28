import unittest
from claim_conflicts import conflicts,validate

class ClaimConflictsTests(unittest.TestCase):
    def record(self,agent,position,scope="positive integers"):
        return dict(agent=agent,position=position,statement="Lemma A holds",scope=scope)
    def test_opposition(self):
        result=conflicts([self.record("a","supports"),self.record("b","refutes")])
        self.assertEqual(len(result),1)
        self.assertFalse(result[0]["scientifically_verified"])
    def test_scope(self):
        self.assertEqual(conflicts([self.record("a","supports"),self.record("b","refutes","real numbers")]),[])
    def test_same_agent(self):
        self.assertEqual(conflicts([self.record("a","supports"),self.record("a","refutes")]),[])
    def test_uncertainty(self):
        self.assertEqual(conflicts([self.record("a","supports"),self.record("b","uncertain")]),[])
    def test_invalid(self):
        with self.assertRaises(ValueError):
            validate({"statement":"x","scope":"y","position":"proved"})
