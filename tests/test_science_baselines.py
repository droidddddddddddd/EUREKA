import unittest
from frontier_experiments import orbital_baseline,sorting_baseline
class ScienceBaselines(unittest.TestCase):
    def test_sort(self):
        r=sorting_baseline()
        self.assertEqual(r["inputs_tested"],256)
        self.assertEqual(r["failures"],0)
    def test_orbit(self):
        rows=orbital_baseline()["runs"]
        self.assertGreater(rows[0]["max_absolute_energy_error"],rows[-1]["max_absolute_energy_error"])
