import sqlite3
import unittest
import scientific_graph as g

class ScientificGraphTest(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.addCleanup(self.c.close)
        self.c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY)")
        self.c.execute("INSERT INTO missions VALUES('m')")
        g.schema(self.c)
        for x in ("a","b","c","alternative"):
            g.add_claim(self.c,x,"m",x)
    def test_cascade(self):
        g.add_dependency(self.c,"b","a")
        g.add_dependency(self.c,"c","b")
        g.record_refutation(self.c,"a","review-1")
        self.assertEqual(g.assessment(self.c,"c")["refuted_dependencies"],["a"])
        self.assertEqual(g.assessment(self.c,"b")["dependency_status"],"reassessment_required")
        self.assertEqual(g.assessment(self.c,"alternative")["dependency_status"],"no_recorded_refuted_dependency")
        self.assertEqual(g.assessment(self.c,"c")["state"],"candidate")
        self.assertFalse(g.assessment(self.c,"c")["scientifically_verified"])
    def test_cycle(self):
        g.add_dependency(self.c,"b","a")
        g.add_dependency(self.c,"c","b")
        with self.assertRaises(ValueError):g.add_dependency(self.c,"a","c")
        with self.assertRaises(ValueError):g.add_dependency(self.c,"a","a")
    def test_late_dependency(self):
        g.record_refutation(self.c,"a","review-1")
        g.add_dependency(self.c,"b","a")
        self.assertEqual(g.assessment(self.c,"b")["refuted_dependencies"],["a"])
