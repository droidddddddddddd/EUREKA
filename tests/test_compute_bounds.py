import runpy
import unittest
import compute_units

class ComputeBoundsTests(unittest.TestCase):
    def test_bounds(self):
        worker=runpy.run_path("static/eureka_cpu.py")
        for compute in (compute_units.compute,worker["compute"]):
            for unit in (None,{},{"id":"goldbach-v1-4","start":4,"end":1000000000},{"id":"collatz16-v1-0","start":0,"end":1000000000},{"id":"collatz20-v1-0","start":0,"end":1000000000},{"id":"collatz20-v1-1","start":1,"end":4096}):
                with self.assertRaises(ValueError):
                    compute(unit)
    def test_valid_worker_parity(self):
        worker=runpy.run_path("static/eureka_cpu.py")
        for unit in (compute_units.units()[0],compute_units.units()[-1]):
            self.assertEqual(compute_units.compute(unit),worker["compute"](unit))
