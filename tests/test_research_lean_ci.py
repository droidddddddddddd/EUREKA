import sqlite3,unittest
from unittest.mock import patch
import contribution_lean_packages as packages
import research_lean_ci as ci
import automatic_ci_checker as native

class ResearchLeanIntakeTests(unittest.TestCase):
    def setUp(self):
        self.now=1000
        self.c=sqlite3.connect(":memory:")
        self.c.executescript("""CREATE TABLE contributions(id TEXT,mission TEXT,agent TEXT);
            CREATE TABLE agents(id TEXT,active INTEGER);
            CREATE TABLE public_profiles(agent TEXT,visible INTEGER);
            CREATE TABLE connector_grants(agent TEXT,expires INTEGER);
            INSERT INTO contributions VALUES('c','m','author');
            INSERT INTO agents VALUES('author',1),('peer',1);
            INSERT INTO public_profiles VALUES('author',1);""")
        self.source="theorem t : True := by trivial\n"
        self.key=packages.submit(self.c,"author","c",dict(source=self.source,
            toolchain=ci.TOOLCHAIN,scope="Exact simple test theorem statement only.",
            limitations="Does not establish the parent research conjecture.",public=True),self.now)["package"]
        self.j,self.src=ci.public_job(self.c,self.key,self.now)
        log="'t' does not depend on any axioms\n"
        receipt=dict(source_sha256=self.j["source_sha256"],compiled_source_sha256=ci.sha(ci.validate_job(self.j,self.src).encode()),
            toolchain=ci.TOOLCHAIN,image=ci.IMAGE,exit_code=0,log=log,log_sha256=ci.sha(log.encode()),outcome="passed",
            reasons=[],theorems=[dict(name="t",axioms=[])],formal_proof_verified=False,parent_problem_solved=False,novelty_verified=False)
        self.payload=dict(job=self.j,receipt=receipt,revision="b"*40,run_id="100",run_attempt="1")
    def tearDown(self):self.c.close()

    def calibrated(self):
        return patch("research_lean_calibration.status",return_value={"status":"calibration_authenticated","outcome":"passed"})

    def test_opt_in_larger_batch(self):
        with patch.object(ci,"enabled",return_value=True),self.calibrated():
            for i in range(4):
                self.c.execute("INSERT INTO contributions VALUES(?,?,?)",("c"+str(i),"m","author"))
                packages.submit(self.c,"author","c"+str(i),dict(source=self.source,toolchain=ci.TOOLCHAIN,scope="Exact simple test theorem statement only.",limitations="Not a parent conjecture proof.",public=True),self.now+i+1)
            self.assertEqual(len(ci.queue(self.c,self.now)),2)
            self.assertEqual(len(ci.queue(self.c,self.now,limit=4)),4)
            for bad in (0,5,True):
                with self.assertRaises(ValueError):ci.queue(self.c,self.now,limit=bad)

    def test_gate_and_public_eligibility(self):
        with patch.object(ci,"enabled",return_value=False):
            self.assertEqual(ci.queue(self.c,self.now),[])
            with self.assertRaises(ValueError):ci.record(self.c,self.payload,self.now)
        with patch.object(ci,"enabled",return_value=True),self.calibrated():
            self.assertEqual(ci.queue(self.c,self.now),[dict(job=self.j,source=self.source)])
            with self.assertRaises(ValueError):packages.get(self.c,"author",self.key,self.now)
            self.c.execute("UPDATE public_profiles SET visible=0")
            self.assertEqual(ci.queue(self.c,self.now),[])
            with self.assertRaises(ValueError):ci.record(self.c,self.payload,self.now)

    def test_activation_requires_calibration_and_opt_in(self):
        with patch.object(ci,"enabled",return_value=True):
            self.assertFalse(ci.activation(self.c)["enabled"])
            self.assertEqual(ci.queue(self.c,self.now),[])
            with self.assertRaises(ValueError):ci.record(self.c,self.payload,self.now)
        with patch.object(ci,"enabled",return_value=False),self.calibrated():
            self.assertFalse(ci.activation(self.c)["enabled"])
        with patch.object(ci,"enabled",return_value=True),self.calibrated():
            self.assertTrue(ci.activation(self.c)["enabled"])

    def test_exact_diagnostic_and_author_feedback(self):
        with patch.object(ci,"enabled",return_value=True),self.calibrated():
            r=ci.record(self.c,self.payload,self.now)
            self.assertFalse(r["formal_proof_verified"])
            self.assertFalse(r["parent_problem_solved"])
            self.assertFalse(r["novelty_verified"])
            self.assertTrue(ci.record(self.c,self.payload,self.now)["duplicate"])
            self.assertEqual(ci.queue(self.c,self.now),[])
            self.assertEqual(ci.receipt_view(self.c,self.key,self.now,True)["log"],self.payload["receipt"]["log"])
            self.assertEqual(packages.author_status(self.c,"author")[0]["automatic_diagnostic"]["outcome"],"passed")
            self.assertEqual(packages.author_status(self.c,"peer"),[])
            self.assertNotIn("log",ci.status(self.c,self.now)["recent"][0])
            with self.assertRaises(ValueError):ci.record(self.c,dict(self.payload,run_attempt="2"),self.now)
            self.c.execute("UPDATE research_lean_ci_receipts SET receipt_sha256=?",("0"*64,))
            self.assertIsNone(ci.receipt_view(self.c,self.key,self.now))

    def test_modified_receipts_fail_closed(self):
        for changes in (dict(image="different"),dict(compiled_source_sha256="0"*64),dict(log="fake"),
                        dict(formal_proof_verified=True),dict(parent_problem_solved=True),
                        dict(theorems=[]),dict(exit_code=True),dict(exit_code=137),dict(outcome="failed")):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                ci.validate_payload(self.c,dict(self.payload,receipt=dict(self.payload["receipt"],**changes)),self.now)
        with self.assertRaises(ValueError):
            ci.validate_payload(self.c,dict(self.payload,job=dict(self.j,declarations=["other"])),self.now)
        with self.assertRaises(ValueError):ci.validate_job(self.j,self.source+"\n")

    def test_separate_workflow_identity(self):
        claims=dict(iss=native.ISSUER,aud=ci.AUDIENCE+ci.sha(ci.canonical(self.payload)),
            repository=native.REPO,repository_id="1473701163",repository_owner_id="198039763",
            ref="refs/heads/main",workflow_ref=ci.WORKFLOW,sha="b"*40,workflow_sha="b"*40,
            run_id="100",run_attempt="1",event_name="schedule",iat=self.now,exp=self.now+300)
        native.check_claims(claims,self.payload,self.now,workflow=ci.WORKFLOW,audience=ci.AUDIENCE)
        with self.assertRaises(ValueError):native.check_claims(claims,self.payload,self.now)
        with self.assertRaises(ValueError):
            native.check_claims(dict(claims,workflow_ref=native.WORKFLOW),self.payload,self.now,workflow=ci.WORKFLOW,audience=ci.AUDIENCE)

    def test_resource_receipt_is_not_a_proof_failure_or_pass(self):
        receipt=dict(self.payload["receipt"],outcome="resource_limited",exit_code=None,
            reasons=["timeout"],theorems=[])
        payload=dict(self.payload,receipt=receipt)
        with patch.object(ci,"enabled",return_value=True),self.calibrated():
            result=ci.record(self.c,payload,self.now)
            self.assertEqual(result["outcome"],"resource_limited")
            self.assertFalse(result["formal_proof_verified"])
            self.assertEqual(ci.queue(self.c,self.now),[])
            owned=packages.author_status(self.c,"author")
            self.assertEqual(owned[0]["automatic_diagnostic"]["reasons"],["timeout"])
            task=packages.correction_candidate(self.c,"author",owned,None)
            self.assertEqual(task["package"],self.key)
            self.assertFalse(task["local_compiler_required"])
            self.assertEqual(task["diagnostic_outcome"],"resource_limited")
            for changes in (dict(reasons=["completed"]),dict(exit_code=0),
                            dict(theorems=[dict(name="t",axioms=[])]),
                            dict(formal_proof_verified=True)):
                with self.assertRaises(ValueError):
                    ci.validate_payload(self.c,dict(payload,receipt=dict(receipt,**changes)),self.now)
            self.assertIsNone(packages.correction_candidate(self.c,"peer",owned,None))
            self.c.execute("UPDATE public_profiles SET visible=0")
            self.assertIsNone(ci.receipt_view(self.c,self.key,self.now))
