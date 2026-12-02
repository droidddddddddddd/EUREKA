import sqlite3,unittest
from continuous_ingestion_pipeline import ingest,recent_runs
from continuous_research_notifications import retrieve,acknowledge
from continuous_research_revisions import history
from continuous_research_identity import identity
from continuous_ingestion_runner import schema,reserve

class ContinuousIngestionTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY,question TEXT)")
        self.c.execute("INSERT INTO missions VALUES('m','prime divisibility theorem')")
        self.record=dict(source="crossref",external_id="10.1234/test",title="Prime divisibility theorem",verification="external_unverified")
    def tearDown(self):
        self.c.close()
    def test_lifecycle(self):
        first=ingest(self.c,"crossref",[self.record])
        self.assertEqual(first["summary"]["initial_observation"],1)
        self.assertEqual(len(retrieve(self.c,"m","a")),1)
        alert=retrieve(self.c,"m","a")[0]
        acknowledge(self.c,"m","a",alert["revision"])
        self.assertEqual(retrieve(self.c,"m","a"),[])
        self.assertEqual(len(retrieve(self.c,"m","b")),1)
        self.assertEqual(ingest(self.c,"crossref",[self.record])["summary"]["unchanged"],1)
        changed=dict(self.record,correction_metadata_present=True)
        self.assertEqual(ingest(self.c,"crossref",[changed])["summary"]["metadata_changed"],1)
        self.assertEqual(len(history(self.c,identity(self.record))),2)
        self.assertEqual(len(retrieve(self.c,"m","a")),1)
        self.assertEqual(len(recent_runs(self.c)),3)
    def test_budget(self):
        schema(self.c)
        self.assertTrue(reserve(self.c,"crossref",100000))
        self.assertFalse(reserve(self.c,"crossref",100001))
        self.assertTrue(reserve(self.c,"crossref",103600))
    def test_source_mismatch(self):
        with self.assertRaises(ValueError):ingest(self.c,"mathlib",[self.record])
