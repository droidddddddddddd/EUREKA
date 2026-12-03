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
        results=[compute(u) for u in units() if u["id"].startswith("collatz16-")]
        self.assertEqual(sum(r["tested"] for r in results),65536)
        self.assertEqual(sum(r["certified_classes"] for r in results),collatz(16)["certified_classes"])
    def test_worker_parity(self):
        import runpy
        worker=runpy.run_path("static/eureka_cpu.py")
        self.assertEqual(worker["units"](),units())
        self.assertEqual(worker["compute"](units()[-1]),compute(units()[-1]))

    def test_extended_partition_and_independent_affine_reproduction(self):
        import hashlib,json,math
        work=[u for u in units() if u["id"].startswith("collatz20-")]
        self.assertEqual(len(work),256)
        self.assertEqual([(u["start"],u["end"]) for u in work],[(i,i+4095) for i in range(0,1<<20,4096)])
        def orbit(n):
            for _ in range(20):n=(3*n+1)//2 if n%2 else n//2
            return n
        denominator=1<<20
        for unit in (work[0],work[-1]):
            rows=[]
            for r in range(unit["start"],unit["end"]+1):
                y=orbit(r)
                a=orbit(r+denominator)-y
                b=denominator*y-a*r
                if a<denominator:
                    rows.append([r,a,b,max(2,b//(denominator-a)+1)])
            actual=compute(unit)
            self.assertEqual(actual["sha256"],hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest())
            self.assertEqual(actual["certified_classes"],len(rows))
            self.assertEqual(actual["unresolved_classes"],4096-len(rows))
            self.assertEqual(actual["tested"],4096)
