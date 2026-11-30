import sqlite3
import hashlib
import json
import unittest
from formal_catalog import schema
from formal_proofs import enqueue
from formal_checker import job, stage_report, mission_status

class FormalPipelineIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.c.row_factory = sqlite3.Row
        schema(self.c)
        self.target = "theorem demo : True := by trivial"
        self.h = hashlib.sha256(self.target.encode()).hexdigest()
        self.toolchain = "leanprover/lean4:v4.19.0"
        self.c.execute("INSERT INTO formal_targets VALUES(?,?,?,?,?)",
            ("t", "m", json.dumps({"target": self.target, "toolchain": self.toolchain}), self.h, "unverified"))

    def tearDown(self):
        self.c.close()

    def test_duplicate_and_unverified(self):
        a = enqueue(self.c, "m", "agent", "by trivial")
        self.assertEqual(a, enqueue(self.c, "m", "agent", "by trivial"))
        self.assertFalse(a["formal_proof_verified"])
        self.assertEqual(job(self.c, a["artifact_id"])["proof"], "by trivial")

    def test_tampered_artifact_rejected(self):
        a = enqueue(self.c, "m", "agent", "by trivial")
        self.c.execute("UPDATE formal_proofs SET proof='changed'")
        with self.assertRaises(ValueError):
            job(self.c, a["artifact_id"])

    def test_tampered_target_rejected(self):
        a = enqueue(self.c, "m", "agent", "by trivial")
        self.c.execute("UPDATE formal_targets SET manifest=?", (json.dumps({"target": "False", "toolchain": self.toolchain}),))
        with self.assertRaises(ValueError):
            job(self.c, a["artifact_id"])

    def test_report_is_not_certification(self):
        a = enqueue(self.c, "m", "agent", "by trivial")
        report = dict(artifact=a["artifact_id"], target_sha256=self.h,
            toolchain=self.toolchain, outcome="passed", log_sha256="a"*64,
            checker_revision="b"*40)
        result = stage_report(self.c, report)
        self.assertFalse(result["formal_proof_verified"])
        self.assertEqual(mission_status(self.c, "m")[0]["status"], "awaiting_audit")
        with self.assertRaises(ValueError):
            stage_report(self.c, dict(report, outcome="failed"))
        with self.assertRaises(ValueError):
            stage_report(self.c, dict(report, target_sha256="c"*64))

    def test_unknown_target_rejected(self):
        with self.assertRaises(ValueError):
            enqueue(self.c, "unknown", "agent", "by trivial")

    def test_report_validation_and_nonpassing_outcomes(self):
        a = enqueue(self.c, "m", "agent", "by trivial")
        report = dict(artifact=a["artifact_id"], target_sha256=self.h,
            toolchain=self.toolchain, outcome="failed", log_sha256="a"*64,
            checker_revision="b"*40)
        for changes in ({"toolchain":"unpinned"}, {"log_sha256":"invalid"},
                        {"checker_revision":"main"}, {"outcome":"incomplete"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                stage_report(self.c, dict(report, **changes))
        self.assertEqual(mission_status(self.c, "m")[0]["status"], "awaiting_checker")
        for outcome in ("failed", "timeout", "error"):
            artifact = enqueue(self.c, "m", "fixture-"+outcome, "by trivial")["artifact_id"]
            entry = dict(report, artifact=artifact, outcome=outcome)
            result = stage_report(self.c, entry)
            self.assertFalse(result["formal_proof_verified"])
            self.assertFalse(result["novelty_verified"])
            self.assertEqual(result, stage_report(self.c, entry))
        self.assertTrue(all(not row["formal_proof_verified"] for row in mission_status(self.c,"m")))

if __name__ == "__main__":
    unittest.main()
