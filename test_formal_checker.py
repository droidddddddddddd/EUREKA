import sqlite3,unittest,json,hashlib
from formal_catalog import schema
from formal_proofs import enqueue
from formal_checker import queue,job,stage_report,mission_status

class CheckerQueueTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.row_factory=sqlite3.Row
        schema(self.c)
        self.h=hashlib.sha256(b"True").hexdigest()
        self.c.execute("INSERT INTO formal_targets VALUES(?,?,?,?,?)",("target","mission",json.dumps({"toolchain":"fixture","target":"True"}),self.h,"unverified"))
    def tearDown(self):self.c.close()
    def test_lifecycle(self):
        artifact=enqueue(self.c,"mission","agent","by trivial")["artifact_id"]
        self.assertEqual(queue(self.c)[0]["artifact"],artifact)
        self.assertEqual(job(self.c,artifact)["proof"],"by trivial")
        report=dict(artifact=artifact,target_sha256=self.h,toolchain="fixture",outcome="passed",log_sha256="a"*64,checker_revision="b"*40)
        with self.assertRaises(ValueError):stage_report(self.c,{**report,"target_sha256":"c"*64})
        self.assertFalse(stage_report(self.c,report)["formal_proof_verified"])
        self.assertEqual(queue(self.c),[])
        self.assertEqual(mission_status(self.c,"mission")[0]["status"],"awaiting_audit")
        self.assertFalse(mission_status(self.c,"mission")[0]["novelty_verified"])
        with self.assertRaises(ValueError):stage_report(self.c,{**report,"outcome":"failed"})
    def test_duplicate_artifact(self):
        first=enqueue(self.c,"mission","agent","by trivial")
        self.assertEqual(first,enqueue(self.c,"mission","agent","by trivial"))
        self.assertEqual(len(queue(self.c)),1)
