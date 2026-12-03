import sqlite3,unittest
from unittest.mock import patch
import research_lean_calibration as cal
import research_lean_ci as ci
import automatic_ci_checker as native

class ResearchCalibrationTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        compiled=ci.validate_job(cal.JOB,cal.SOURCE)
        log="'eureka_calibration' does not depend on any axioms\n"
        self.r=dict(source_sha256=cal.JOB["source_sha256"],compiled_source_sha256=ci.sha(compiled.encode()),
            toolchain=ci.TOOLCHAIN,image=ci.IMAGE,exit_code=0,log=log,log_sha256=ci.sha(log.encode()),
            outcome="passed",reasons=[],theorems=[dict(name="eureka_calibration",axioms=[])],
            formal_proof_verified=False,parent_problem_solved=False,novelty_verified=False)
        self.payload=dict(job=cal.JOB,revision="b"*40,run_id="100",run_attempt="1",receipt=self.r)
    def tearDown(self):self.c.close()

    def test_separate_fixed_calibration_even_when_disabled(self):
        self.assertEqual(cal.status(self.c)["status"],"awaiting_calibration")
        with patch.object(ci,"enabled",return_value=False):
            r=cal.record(self.c,self.payload,1000)
            self.assertTrue(r["calibration_only"])
            self.assertFalse(r["formal_proof_verified"])
            self.assertEqual(cal.record(self.c,self.payload,1001),r)
            self.assertEqual(cal.status(self.c)["created"],1000)
            self.assertEqual(cal.status(self.c)["workflow_run"],100)
            newer=dict(self.payload,run_id="101")
            cal.record(self.c,newer,1002)
            self.assertEqual(cal.status(self.c)["workflow_run"],101)
            with self.assertRaises(ValueError):cal.record(self.c,self.payload,1003)
        tables={x[0] for x in self.c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertEqual(tables,{"research_lean_calibration"})

    def test_wrong_source_and_tampering(self):
        for changed in (dict(self.payload,job=dict(cal.JOB,mission="real-research")),
            dict(self.payload,receipt=dict(self.r,compiled_source_sha256="0"*64)),
            dict(self.payload,receipt=dict(self.r,formal_proof_verified=True)),
            dict(self.payload,receipt=dict(self.r,log="fake"))):
            with self.assertRaises(ValueError):cal.record(self.c,changed,1000)
        cal.record(self.c,self.payload,1000)
        self.c.execute("UPDATE research_lean_calibration SET receipt_sha256=?",("0"*64,))
        self.assertEqual(cal.status(self.c)["status"],"unavailable")

    def test_distinct_calibration_audience(self):
        claims=dict(iss=native.ISSUER,aud=cal.AUDIENCE+ci.sha(ci.canonical(self.payload)),
            repository=native.REPO,repository_id="1473701163",repository_owner_id="198039763",
            ref="refs/heads/main",workflow_ref=ci.WORKFLOW,sha="b"*40",workflow_sha="b"*40",
            run_id="100",run_attempt="1",event_name="push",iat=1000,exp=1300)
        native.check_claims(claims,self.payload,1000,workflow=ci.WORKFLOW,audience=cal.AUDIENCE)
        with self.assertRaises(ValueError):native.check_claims(claims,self.payload,1000,workflow=ci.WORKFLOW,audience=ci.AUDIENCE)
