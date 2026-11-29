import sqlite3
import unittest
from research_radar import ingest

class RadarTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
    def tearDown(self):
        self.c.close()
    def test_versions_share_candidate(self):
        a=ingest(self.c,"arxiv","2611.12345v1","Example","Abstract")
        b=ingest(self.c,"arxiv","2611.12345v2","Example","Updated abstract")
        self.assertEqual(a["candidate"],b["candidate"])
        self.assertNotEqual(a["observation"],b["observation"])
        self.assertEqual(b,ingest(self.c,"arxiv","2611.12345v2","Example","Updated abstract"))
        self.assertEqual(self.c.execute("SELECT count(*) FROM radar_candidates").fetchone()[0],1)
        self.assertEqual(self.c.execute("SELECT count(*) FROM radar_observations").fetchone()[0],2)
    def test_review_only(self):
        a=ingest(self.c,"iacr-eprint","2026/123","Example","Abstract")
        self.assertFalse(a["source_verified"])
        self.assertFalse(a["novelty_verified"])
        self.assertFalse(a["mission_created"])
    def test_reject_unapproved_sources(self):
        for source,identifier in [("other","123"),("arxiv","https://example.org"),("iacr-eprint","../123")]:
            with self.assertRaises(ValueError):
                ingest(self.c,source,identifier,"Example","Abstract")
