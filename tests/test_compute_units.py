import unittest
from compute_units import units,compute
class ComputeUnits(unittest.TestCase):
    def test_coverage(self):
        self.assertEqual([n for u in units() for n in range(u["start"],u["end"]+1,2)],list(range(4,20001,2)))
    def test_reproduction(self):
        u=units()[0]
        self.assertEqual(compute(u),compute(u))
        self.assertEqual(compute(u)["counterexamples"],[])
        self.assertEqual(compute(u)["tested"],500)
