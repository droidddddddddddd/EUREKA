import sqlite3
import unittest
from scientific_graph import schema,add_claim,add_dependency,assessment
from scientific_adjudication import adjudicate_refutation

class AdjudicationTests(unittest.TestCase):
    def test_cascade(self):
        c=sqlite3.connect(":memory:")
        self.addCleanup(c.close)
        c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY)")
        c.execute("INSERT INTO missions VALUES('m')")
        schema(c)
        for x in ("a","b","c","d"):
            add_claim(c,x,"m",x)
        add_dependency(c,"b","a")
        add_dependency(c,"c","b")
        result=adjudicate_refutation(c,"a","validated evidence reference")
        self.assertEqual([x["claim"] for x in result["affected"]],["b","c"])
        for x in result["affected"]:
            self.assertEqual(x["state"],"candidate")
            self.assertEqual(x["dependency_status"],"reassessment_required")
        self.assertEqual(assessment(c,"d")["dependency_status"],"no_recorded_refuted_dependency")
        with self.assertRaises(ValueError):
            adjudicate_refutation(c,"a","duplicate")
