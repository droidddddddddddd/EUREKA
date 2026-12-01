import sqlite3
import unittest
import scientific_graph as g
import scientific_lineages as l
import scientific_merges as m

class MergeTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.addCleanup(self.c.close)
        self.c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY)")
        self.c.execute("INSERT INTO missions VALUES('m')")
        g.schema(self.c)
        l.schema(self.c)
        m.schema(self.c)
        for x in ("base","a","b","combined"):
            g.add_claim(self.c,x,"m",x)
        l.create(self.c,"a","a","r1")
        l.create(self.c,"b","b","r2")
        l.create(self.c,"combined","combined","r3",["a","b"])
        g.add_dependency(self.c,"a","base")
    def test_review_and_hold(self):
        self.assertEqual(m.readiness(self.c,"combined")["status"],"awaiting_assumption_review")
        m.record_review(self.c,"combined","review1",True)
        self.assertEqual(m.readiness(self.c,"combined")["status"],"eligible_for_fresh_verification")
        self.assertFalse(m.readiness(self.c,"combined")["scientifically_verified"])
        g.record_refutation(self.c,"base","review2")
        self.assertEqual(m.readiness(self.c,"combined")["status"],"dependency_reassessment_required")
    def test_incompatible(self):
        m.record_review(self.c,"combined","review1",False)
        self.assertEqual(m.readiness(self.c,"combined")["status"],"incompatible_assumptions")
