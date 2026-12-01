import sqlite3
import unittest
import scientific_graph as g
import scientific_evidence as e

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.addCleanup(self.c.close)
        self.c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY)")
        self.c.execute("INSERT INTO missions VALUES('m')")
        g.schema(self.c)
        e.schema(self.c)
        g.add_claim(self.c,"a","m","candidate")
    def test_profile(self):
        e.record(self.c,"e1","a","artifact1","r1","replication","supports")
        e.record(self.c,"e2","a","artifact2","r1","formal_check","supports")
        e.record(self.c,"e3","a","artifact3","r2","counterexample","challenges")
        p=e.profile(self.c,"a")
        self.assertEqual(p["distinct_reporter_count"],2)
        self.assertTrue(p["challenge_present"])
        self.assertFalse(p["scientifically_verified"])
        self.assertIsNone(p["confidence_probability"])
        self.assertEqual(p["evidence_counts"]["replication"]["supports"],1)
    def test_duplicate_artifact(self):
        e.record(self.c,"e1","a","artifact1","r1","replication","supports")
        with self.assertRaises(sqlite3.IntegrityError):
            e.record(self.c,"e2","a","artifact1","r2","replication","supports")
