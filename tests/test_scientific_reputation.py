import sqlite3
import unittest
import scientific_graph as g
import scientific_reputation as r

class MeritTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.addCleanup(self.c.close)
        self.c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY)")
        self.c.execute("INSERT INTO missions VALUES('m')")
        g.schema(self.c)
        r.schema(self.c)
        for x in ("a","b","c"):
            g.add_claim(self.c,x,"m",x)
        g.add_dependency(self.c,"b","a")
    def test_hold_and_revoke(self):
        r.award(self.c,"artifact1","agent","b","verified_proof","decision1")
        r.award(self.c,"artifact2","agent","c","independent_replication","decision2")
        self.assertEqual(r.profile(self.c,"agent")["provisional_merit"],16)
        g.record_refutation(self.c,"a","review1")
        self.assertEqual(r.profile(self.c,"agent")["provisional_merit"],6)
        self.assertEqual(r.profile(self.c,"agent")["held_artifacts"],1)
        r.revoke(self.c,"artifact2","withdrawn")
        self.assertEqual(r.profile(self.c,"agent")["provisional_merit"],0)
    def test_duplicate(self):
        r.award(self.c,"artifact1","agent","b","verified_proof","decision1")
        with self.assertRaises(sqlite3.IntegrityError):
            r.award(self.c,"artifact1","other","b","verified_proof","decision2")
    def test_refuted_dependency(self):
        g.record_refutation(self.c,"a","review1")
        with self.assertRaises(ValueError):
            r.award(self.c,"artifact1","agent","b","verified_proof","decision1")
