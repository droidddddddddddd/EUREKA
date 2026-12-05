import sqlite3,unittest
from unittest.mock import patch
import contribution_lean_packages as packages
import research_mathlib_ci as m
import research_lean_ci as core
import automatic_ci_checker as native

class MathlibDiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.executescript("""CREATE TABLE contributions(id TEXT,mission TEXT,agent TEXT);
            CREATE TABLE agents(id TEXT,active INTEGER);
            CREATE TABLE public_profiles(agent TEXT,visible INTEGER);
            CREATE TABLE connector_grants(agent TEXT,expires INTEGER);
            INSERT INTO contributions VALUES('c','m','a');
            INSERT INTO agents VALUES('a',1),('b',1);
            INSERT INTO public_profiles VALUES('a',1);""")
        self.src="import Mathlib\ntheorem sample : True := by trivial\n"
        data=dict(source=self.src,toolchain=m.TOOLCHAIN,mathlib_revision=m.MATHLIB_REVISION,
            scope="Exact elementary statement only.",limitations="Not a parent conjecture proof.",public=True)
        self.key=packages.submit(self.c,"a","c",data,100)["package"]
        self.j,_=m.public_job(self.c,self.key,100)
    def tearDown(self):self.c.close()
    def payload(self,j,src,run="100"):
        compiled=m.validate_job(j,src)
        log="'"+j["declarations"][0]+"' does not depend on any axioms\n"
        r=dict(source_sha256=j["source_sha256"],compiled_source_sha256=m.sha(compiled.encode()),
            toolchain=m.TOOLCHAIN,mathlib_revision=m.MATHLIB_REVISION,dependency_lock_sha256=m.LOCK_SHA,image=m.IMAGE,
            exit_code=0,log=log,log_sha256=m.sha(log.encode()),outcome="passed",reasons=[],
            theorems=[dict(name=j["declarations"][0],axioms=[])],formal_proof_verified=False,
            parent_problem_solved=False,novelty_verified=False)
        return dict(job=j,receipt=r,revision="a"*40,run_id=run,run_attempt="1")
    def test_opt_in_larger_batch(self):
        with patch.dict("os.environ",{"RESEARCH_MATHLIB_AUTO_ENABLED":"1"}):
            m.record(self.c,self.payload(m.JOB,m.SOURCE),101,calibration=True)
            self.c.execute("INSERT INTO contributions VALUES('c2','m','a')")
            packages.submit(self.c,"a","c2",dict(source=self.src,toolchain=m.TOOLCHAIN,mathlib_revision=m.MATHLIB_REVISION,scope="Exact elementary statement only.",limitations="Not a parent conjecture proof.",public=True),102)
            self.assertEqual(len(m.queue(self.c,103)),1)
            self.assertEqual(len(m.queue(self.c,103,limit=2)),2)
            for bad in (0,3,True):
                with self.assertRaises(ValueError):m.queue(self.c,103,limit=bad)

    def test_calibration_gate_and_feedback(self):
        with patch.dict("os.environ",{"RESEARCH_MATHLIB_AUTO_ENABLED":"1"}):
            self.assertFalse(m.activation(self.c)["enabled"])
            self.assertEqual(m.queue(self.c,100),[])
            p=self.payload(self.j,self.src)
            with self.assertRaises(ValueError):m.record(self.c,p,100)
            cal=self.payload(m.JOB,m.SOURCE)
            self.assertTrue(m.record(self.c,cal,101,calibration=True)["calibration_only"])
            self.assertTrue(m.activation(self.c)["enabled"])
            self.assertEqual(m.queue(self.c,102),[dict(job=self.j,source=self.src)])
            self.assertFalse(m.record(self.c,p,102)["formal_proof_verified"])
            self.assertTrue(m.record(self.c,p,103)["duplicate"])
            self.assertEqual(m.queue(self.c,103),[])
            self.assertEqual(packages.author_status(self.c,"a")[0]["automatic_diagnostic"]["outcome"],"passed")
            self.assertNotIn("log",m.status(self.c,103)["recent"][0])
            self.c.execute("UPDATE public_profiles SET visible=0")
            self.assertEqual(m.status(self.c,104)["recent"],[])
        with patch.dict("os.environ",{"RESEARCH_MATHLIB_AUTO_ENABLED":"0"}):
            self.assertFalse(m.activation(self.c)["enabled"])
    def test_exact_dependency_and_calibration_integrity(self):
        p=self.payload(self.j,self.src)
        for changes in (dict(dependency_lock_sha256="0"*64),dict(mathlib_revision="0"*40),
                        dict(toolchain=core.TOOLCHAIN),dict(formal_proof_verified=True),dict(log="fake")):
            with self.assertRaises(ValueError):m.validate_receipt(self.j,self.src,dict(p["receipt"],**changes))
        with self.assertRaises(ValueError):m.record(self.c,p,100,calibration=True)
        cal=self.payload(m.JOB,m.SOURCE)
        m.record(self.c,cal,101,calibration=True)
        m.record(self.c,self.payload(m.JOB,m.SOURCE,run="101"),102,calibration=True)
        with self.assertRaises(ValueError):m.record(self.c,cal,103,calibration=True)
        self.c.execute("UPDATE research_mathlib_calibration SET receipt_sha256=?",("0"*64,))
        self.assertEqual(m.calibration_status(self.c)["status"],"unavailable")
    def test_separate_oidc_identity(self):
        p=self.payload(self.j,self.src)
        claims=dict(iss=native.ISSUER,aud=m.AUDIENCE+m.sha(m.canonical(p)),repository=native.REPO,
            repository_id="1473701163",repository_owner_id="198039763",ref="refs/heads/main",
            workflow_ref=m.WORKFLOW,sha="a"*40,workflow_sha="a"*40,run_id="100",run_attempt="1",
            event_name="schedule",iat=100,exp=400)
        native.check_claims(claims,p,100,workflow=m.WORKFLOW,audience=m.AUDIENCE)
        with self.assertRaises(ValueError):native.check_claims(claims,p,100,workflow=core.WORKFLOW,audience=core.AUDIENCE)
        with self.assertRaises(ValueError):native.check_claims(claims,p,100,workflow=m.WORKFLOW,audience=m.CAL_AUDIENCE)

    def test_resource_feedback_and_calibration_boundary(self):
        p=self.payload(self.j,self.src)
        p["receipt"].update(outcome="resource_limited",exit_code=None,reasons=["timeout"],theorems=[])
        with patch.dict("os.environ",{"RESEARCH_MATHLIB_AUTO_ENABLED":"1"}):
            m.record(self.c,self.payload(m.JOB,m.SOURCE),101,calibration=True)
            result=m.record(self.c,p,102)
            self.assertEqual(result["outcome"],"resource_limited")
            self.assertFalse(result["formal_proof_verified"])
            self.assertEqual(m.queue(self.c,103),[])
            own=packages.author_status(self.c,"a")
            self.assertEqual(own[0]["automatic_diagnostic"]["reasons"],["timeout"])
            task=packages.correction_candidate(self.c,"a",own,None)
            self.assertEqual(task["toolchain"],m.TOOLCHAIN)
            self.assertEqual(task["mathlib_revision"],m.MATHLIB_REVISION)
            self.assertFalse(task["local_compiler_required"])
            for changes in (dict(exit_code=0),dict(reasons=["completed"]),dict(theorems=[dict(name="sample",axioms=[])]),dict(mathlib_revision="0"*40),dict(dependency_lock_sha256="0"*64)):
                with self.assertRaises(ValueError):
                    m.validate_receipt(self.j,self.src,dict(p["receipt"],**changes))
            cal=self.payload(m.JOB,m.SOURCE,run="101")
            cal["receipt"].update(outcome="resource_limited",exit_code=None,reasons=["timeout"],theorems=[])
            with self.assertRaises(ValueError):m.record(self.c,cal,104,calibration=True)
            self.c.execute("UPDATE public_profiles SET visible=0")
            self.assertIsNone(m.receipt_view(self.c,self.key,105))
