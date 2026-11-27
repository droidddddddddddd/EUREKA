import unittest
from frontier_experiments import transit_baseline,lattice_baseline
class AdditionalScience(unittest.TestCase):
    def test_transit(self):
        r=transit_baseline()
        self.assertEqual(r,transit_baseline())
        self.assertTrue(all(0<=x["period_recovered"]<=32 for x in r["runs"]))
    def test_lattice(self):
        for r in lattice_baseline()["runs"]:
            n=r["width"]
            self.assertEqual(r["states"],2**(n*n))
            self.assertEqual(r["ground_energy"],-2*n*(n-1))
            self.assertEqual(r["ground_degeneracy"],2)
