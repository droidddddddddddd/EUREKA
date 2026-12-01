import sqlite3
import unittest
from research_techniques import register
from technique_assumptions import compare
from technique_transfers import register as transfer,review,retrieve
from theory_graph import snapshot
from theory_recommendations import recommend

class TheoryEngineTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.addCleanup(self.c.close)
        self.c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY,question TEXT)")
        self.c.executemany("INSERT INTO missions VALUES(?,?)",[("a","Prime integer divisibility theorem"),("b","Prime integer divisibility conjecture")])
        self.data=dict(name="Prime integer divisibility",method="Use prime integer factorization",assumptions="Positive prime integers",limitations="Only prime integers",source_lemma=None)
        self.t=register(self.c,"a","author",self.data)["id"]
        self.report=dict(assumptions="Positive integers with explicit primality",method="Compare the original factorization argument",evidence="A reported counterexample needs checking",limitations="No formal verification has been performed",outcome="challenges")
    def test_discovery(self):
        self.assertTrue(register(self.c,"a","author",self.data)["duplicate"])
        self.assertFalse(compare(self.c,self.t,"b","Positive composite integers")["applicability_verified"])
        self.assertTrue(snapshot(self.c,"a")["edges"])
        self.assertEqual(recommend(self.c,"b")["technique_candidates"][0]["technique"],self.t)
    def test_transfer(self):
        with self.assertRaises(ValueError):transfer(self.c,self.t,"a","other",self.report)
        tid=transfer(self.c,self.t,"b","other",self.report)["id"]
        for author in ("author","other"):
            with self.assertRaises(ValueError):review(self.c,tid,author,self.report)
        review(self.c,tid,"reviewer",self.report)
        self.assertTrue(review(self.c,tid,"reviewer",self.report)["duplicate"])
        with self.assertRaises(ValueError):review(self.c,tid,"reviewer",dict(self.report,outcome="supports"))
        self.assertFalse(retrieve(self.c,self.t,"b")["scientifically_verified"])
        self.assertEqual(recommend(self.c,"b")["technique_candidates"][0]["action"],"investigate_conflicting_transfer_evidence")
