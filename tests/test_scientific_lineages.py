import sqlite3
import unittest
import scientific_graph as g
import scientific_lineages as l

class LineageTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.addCleanup(self.c.close)
        self.c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY)")
        self.c.executemany("INSERT INTO missions VALUES(?)",[("m",),("other",)])
        g.schema(self.c)
        l.schema(self.c)
        for x in ("root","a","b","merge"):
            g.add_claim(self.c,x,"m",x)
        g.add_claim(self.c,"foreign","other","foreign")
        l.create(self.c,"root","root","r1")
    def test_parallel_merge(self):
        l.create(self.c,"a","a","r1",["root"])
        l.create(self.c,"b","b","r2",["root"])
        g.record_refutation(self.c,"a","review-1")
        result=l.create(self.c,"merge","merge","r3",["a","b"])
        self.assertEqual(result["kind"],"candidate_merge")
        self.assertEqual(result["parents"],["a","b"])
        self.assertFalse(result["scientifically_verified"])
        self.assertEqual(l.describe(self.c,"a")["state"],"refuted")
        self.assertEqual(l.describe(self.c,"b")["state"],"candidate")
        self.assertEqual(g.reachable(self.c,"merge"),set())
    def test_cross_mission(self):
        with self.assertRaises(ValueError):
            l.create(self.c,"foreign","foreign","r2",["root"])
    def test_duplicate_parents(self):
        with self.assertRaises(ValueError):
            l.create(self.c,"a","a","r2",["root","root"])
