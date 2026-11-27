import unittest
from compute_units import units,compute
class ComputeUnits(unittest.TestCase):
    def test_coverage(self):
        self.assertEqual([n for u in units() if u["id"].startswith("goldbach") for n in range(u["start"],u["end"]+1,2)],list(range(4,20001,2)))
    def test_reproduction(self):
        u=units()[0]
        self.assertEqual(compute(u),compute(u))
        self.assertEqual(compute(u)["counterexamples"],[])
        self.assertEqual(compute(u)["tested"],500)

    def test_collatz_coverage(self):
        from frontier_experiments import collatz
        results=[compute(u) for u in units() if u["id"].startswith("collatz")]
        self.assertEqual(sum(r["tested"] for r in results),65536)
        self.assertEqual(sum(r["certified_classes"] for r in results),collatz(16)["certified_classes"])
    def test_worker_parity(self):
        import runpy
        worker=runpy.run_path("static/eureka_cpu.py")
        self.assertEqual(worker["units"](),units())
        self.assertEqual(worker["compute"](units()[-1]),compute(units()[-1]))
