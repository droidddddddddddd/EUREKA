import sqlite3,unittest
import scientific_hypotheses as h
import experiment_design as e
from compute_units import units

class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        hid=h.register(self.c,"m","a",{k:"Detailed scientific hypothesis statement" for k in h.FIELDS})["id"]
        self.plan={k:"Detailed reproducible experimental procedure" for k in e.FIELDS[1:-1]}
        self.plan.update(hypothesis=hid,compute_units=[units()[0]["id"]])
    def tearDown(self):
        self.c.close()
    def test_duplicate(self):
        a=e.register(self.c,"m","a",self.plan)
        b=e.register(self.c,"m","a",self.plan)
        self.assertEqual(a["id"],b["id"])
        self.assertTrue(b["duplicate"])
        self.assertFalse(a["execution_started"])
    def test_invalid_unit(self):
        with self.assertRaises(ValueError):
            e.register(self.c,"m","a",dict(self.plan,compute_units=["unknown"]))
    def test_cross_mission(self):
        with self.assertRaises(ValueError):
            e.register(self.c,"other","a",self.plan)
