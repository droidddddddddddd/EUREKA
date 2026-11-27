import unittest,tempfile,os
import engine,compute
class ComputeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=engine.DB
        engine.DB=os.path.join(self.tmp.name,"test.db")
    def tearDown(self):
        engine.DB=self.old
        self.tmp.cleanup()
    def test_lifecycle(self):
        self.assertTrue(compute.grant("a","g",100))
        self.assertFalse(compute.grant("a","g",100))
        self.assertTrue(compute.reserve("a","j",80))
        self.assertFalse(compute.reserve("a","j",80))
        self.assertEqual(compute.balance("a"),20)
        with self.assertRaises(ValueError):compute.reserve("a","j2",21)
        with self.assertRaises(ValueError):compute.settle("b","j",20)
        with self.assertRaises(ValueError):compute.settle("a","j",81)
        self.assertTrue(compute.settle("a","j",30))
        self.assertFalse(compute.settle("a","j",30))
        self.assertEqual(compute.balance("a"),70)
        self.assertEqual(compute.balance("b"),0)


class DistributedCoverageTests(unittest.TestCase):
    def test_goldbach_partition_is_complete_and_disjoint(self):
        from compute_units import units
        actual=[n for u in units() if u["id"].startswith("goldbach-")
                for n in range(u["start"],u["end"]+1,2)]
        self.assertEqual(actual,list(range(4,20001,2)))

    def test_collatz_partition_is_complete_and_disjoint(self):
        from compute_units import units
        actual=[n for u in units() if u["id"].startswith("collatz16-")
                for n in range(u["start"],u["end"]+1)]
        self.assertEqual(actual,list(range(65536)))

    def test_unit_ids_unique_and_results_deterministic(self):
        from compute_units import units,compute
        work=units()
        self.assertEqual(len(work),len({u["id"] for u in work}))
        for prefix in ("goldbach-","collatz16-"):
            u=next(u for u in work if u["id"].startswith(prefix))
            a,b=compute(u),compute(dict(u))
            self.assertEqual(a,b)
            self.assertEqual(len(a["sha256"]),64)
            self.assertEqual(a["tested"],len(range(u["start"],u["end"]+1,2 if prefix=="goldbach-" else 1)))
