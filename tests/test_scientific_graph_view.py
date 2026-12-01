import sqlite3
import unittest
import scientific_graph as g
import scientific_lineages as l
from scientific_graph_view import snapshot

class GraphViewTests(unittest.TestCase):
    def test_projection(self):
        c=sqlite3.connect(":memory:")
        self.addCleanup(c.close)
        c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY)")
        c.executemany("INSERT INTO missions VALUES(?)",[("m",),("other",)])
        g.schema(c)
        l.schema(c)
        for x in ("a","b","c"):g.add_claim(c,x,"m",x)
        g.add_claim(c,"private","other","other mission")
        g.add_dependency(c,"b","a")
        l.create(c,"a","a","r1")
        l.create(c,"c","c","r2",["a"])
        g.record_refutation(c,"a","review")
        result=snapshot(c,"m")
        self.assertEqual({n["id"] for n in result["nodes"]},{"a","b","c"})
        self.assertEqual({(e["source"],e["target"],e["kind"]) for e in result["edges"]},{("a","b","dependency"),("a","c","lineage")})
        self.assertEqual(result["nodes"][1]["assessment"],"reassessment_required")
        self.assertTrue(snapshot(c,"m",1)["truncated"])
        self.assertFalse(snapshot(c,"m",1)["edges"])
