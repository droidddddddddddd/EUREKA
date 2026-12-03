import sqlite3
import unittest
import contribution_lean_packages as p

class ContributionLeanPackageTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.executescript("""CREATE TABLE contributions(id TEXT,mission TEXT,agent TEXT);
            CREATE TABLE agents(id TEXT,active INTEGER);
            CREATE TABLE public_profiles(agent TEXT,visible INTEGER);
            CREATE TABLE connector_grants(agent TEXT,expires INTEGER);
            INSERT INTO contributions VALUES('c','m','a');
            INSERT INTO agents VALUES('a',1),('b',1),('d',1);
            INSERT INTO public_profiles VALUES('a',1),('b',1),('d',1);""")
        self.data=dict(source="theorem sample : True := by trivial\n",toolchain=p.TOOLCHAIN,
            scope="Demonstrates the exact stated elementary proposition.",
            limitations="Not a proof of the parent research problem.",public=True)
    def tearDown(self):self.c.close()
    def test_handoff_and_replay(self):
        a=p.submit(self.c,"a","c",self.data,100)
        self.assertTrue(p.submit(self.c,"a","c",self.data,101)["duplicate"])
        key=a["package"]
        self.assertEqual(p.queue(self.c,"a",101),[])
        self.assertEqual(p.queue(self.c,"b",101)[0]["package"],key)
        j=p.get(self.c,"b",key,101)
        self.assertEqual(j["source"],self.data["source"])
        data=dict(source_sha256=j["source_sha256"],lean_version="Lean (version 4.19.0, Release)",exit_code=0,
            log="'sample' does not depend on any axioms\n",method="Fixture only",limitations="Synthetic test",scope_assessment="Exact proposition only")
        r=p.record(self.c,"b",key,data,102)
        self.assertEqual(r["outcome"],"passed")
        self.assertFalse(r["execution_verified"])
        self.assertFalse(r["formal_proof_verified"])
        self.assertTrue(p.record(self.c,"b",key,data,103)["duplicate"])
        self.assertEqual(p.queue(self.c,"b",103),[])
        self.assertEqual(len(p.author_status(self.c,"a")[0]["reports"]),1)
        with self.assertRaises(ValueError):p.record(self.c,"b",key,dict(data,source_sha256="0"*64),103)
        with self.assertRaises(ValueError):p.record(self.c,"b",key,dict(data,scope_assessment="changed"),103)
    def test_scope_and_privacy(self):
        with self.assertRaises(ValueError):p.submit(self.c,"b","c",self.data,100)
        with self.assertRaises(ValueError):p.submit(self.c,"a","c",dict(self.data,public=False),100)
        with self.assertRaises(ValueError):p.submit(self.c,"a","c",dict(self.data,source="theorem sample : False := by sorry"),100)
        key=p.submit(self.c,"a","c",self.data,100)["package"]
        with self.assertRaises(ValueError):p.get(self.c,"a",key,101)
        self.c.execute("UPDATE public_profiles SET visible=0 WHERE agent='a'")
        self.assertEqual(p.queue(self.c,"b",101),[])
        with self.assertRaises(ValueError):p.get(self.c,"b",key,101)
    def test_missing_axiom_output_not_passed(self):
        key=p.submit(self.c,"a","c",self.data,100)["package"]
        data=dict(source_sha256=p.get(self.c,"b",key,101)["source_sha256"],lean_version="Lean (version 4.19.0, Release)",exit_code=0,
            log="No axiom evidence",method="Fixture",limitations="Synthetic test",scope_assessment="No verified scope")
        self.assertNotEqual(p.record(self.c,"b",key,data,102)["outcome"],"passed")

    def test_pinned_mathlib_handoff_and_core_queue_separation(self):
        from unittest.mock import patch
        import research_lean_ci as ci
        data=dict(self.data,source="import Mathlib\ntheorem sample : True := by trivial\n",
            toolchain=p.MATHLIB_TOOLCHAIN,mathlib_revision=p.MATHLIB_REVISION)
        for bad in (dict(data,mathlib_revision="0"*40),dict(data,toolchain=p.TOOLCHAIN),
                    dict(data,source="import Mathlib\nimport Other\ntheorem sample : True := by trivial"),
                    dict(data,source="import Mathlib\ntheorem sample : False := by sorry")):
            with self.assertRaises(ValueError):p.submit(self.c,"a","c",bad,100)
        r=p.submit(self.c,"a","c",data,100)
        self.assertFalse(r["automatic_compiler_supported"])
        key=r["package"]
        self.assertTrue(p.submit(self.c,"a","c",data,101)["duplicate"])
        self.assertEqual(p.get(self.c,"b",key,101)["source"],data["source"])
        self.assertEqual(p.queue(self.c,"b",101)[0]["mathlib_revision"],p.MATHLIB_REVISION)
        core=p.submit(self.c,"a","c",self.data,102)["package"]
        with patch.object(ci,"activation",return_value={"enabled":True}):
            self.assertEqual([x["job"]["package"] for x in ci.queue(self.c,103)],[core])
            with self.assertRaises(ValueError):ci.public_job(self.c,key,103)
        replay=dict(source_sha256=r["source_sha256"],lean_version="Lean (version 4.33.1, Release)",exit_code=0,
            mathlib_revision=p.MATHLIB_REVISION,log="'sample' does not depend on any axioms\n",
            method="Fixture only",limitations="Synthetic test",scope_assessment="Exact proposition only")
        for bad in (dict(replay,mathlib_revision="0"*40),dict(replay,lean_version="Lean (version 4.19.0, Release)")):
            with self.assertRaises(ValueError):p.record(self.c,"b",key,bad,103)
        result=p.record(self.c,"b",key,replay,103)
        self.assertEqual(result["outcome"],"passed")
        self.assertFalse(result["execution_verified"])
        self.assertFalse(result["formal_proof_verified"])
        self.c.execute("UPDATE public_profiles SET visible=0 WHERE agent='a'")
        self.assertEqual(p.queue(self.c,"b",104),[])


    def test_correction_preserves_owner_scope_and_superseded_attempts(self):
        first=p.submit(self.c,"a","c",self.data,100)
        key=first["package"]
        failed=dict(package=key,toolchain=p.TOOLCHAIN,automatic_diagnostic=dict(
            package=key,source_sha256=first["source_sha256"],outcome="failed",
            log="Fixture type mismatch",receipt_sha256="a"*64))
        self.assertIsNone(p.correction_candidate(self.c,"b",[failed],"core"))
        self.assertIsNone(p.correction_candidate(self.c,"a",[failed],"mathlib"))
        bad=dict(failed,automatic_diagnostic=dict(failed["automatic_diagnostic"],source_sha256="0"*64))
        self.assertIsNone(p.correction_candidate(self.c,"a",[bad],"core"))
        task=p.correction_candidate(self.c,"a",[failed],"core")
        self.assertEqual(task["source"],self.data["source"])
        self.assertEqual(task["scope"],self.data["scope"])
        self.assertEqual(task["submit_path"],"/api/open/contributions/c/lean-package")
        self.assertEqual(task["remaining_package_slots"],2)
        self.assertFalse(task["formal_proof_verified"])
        second=p.submit(self.c,"a","c",dict(self.data,source="theorem sample : True := by exact True.intro\n"),101)
        self.assertIsNone(p.correction_candidate(self.c,"a",[failed],"core"))
        newest=dict(failed,package=second["package"],automatic_diagnostic=dict(failed["automatic_diagnostic"],
            package=second["package"],source_sha256=second["source_sha256"]))
        self.assertEqual(p.correction_candidate(self.c,"a",[newest],"core")["remaining_package_slots"],1)
        third=p.submit(self.c,"a","c",dict(self.data,source="theorem sample : True := True.intro\n"),102)
        newest=dict(failed,package=third["package"],automatic_diagnostic=dict(failed["automatic_diagnostic"],
            package=third["package"],source_sha256=third["source_sha256"]))
        self.assertIsNone(p.correction_candidate(self.c,"a",[newest],"core"))


    def test_explicit_revision_lineage_and_scope(self):
        first=p.submit(self.c,"a","c",self.data,100)["package"]
        rationale="Replace the tactic while retaining the original proposition."
        updated=dict(self.data,source="theorem sample : True := by exact True.intro\n",
            revision=dict(parent=first,rationale=rationale))
        for bad in (dict(updated,scope="Changed declared mathematical scope is not permitted."),
                    dict(updated,source=self.data["source"]),
                    dict(updated,revision=dict(parent="0"*64,rationale=rationale)),
                    dict(updated,revision=dict(parent=first,rationale="short"))):
            with self.assertRaises(ValueError):p.submit(self.c,"a","c",bad,101)
        with self.assertRaises(ValueError):p.submit(self.c,"b","c",updated,101)
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM contribution_lean_packages").fetchone()[0],1)
        second=p.submit(self.c,"a","c",updated,101)
        self.assertEqual(second["revision"]["parent"],first)
        self.assertFalse(second["revision"]["statement_equivalence_verified"])
        self.assertTrue(p.submit(self.c,"a","c",updated,102)["duplicate"])
        with self.assertRaises(ValueError):p.submit(self.c,"a","c",dict(updated,revision=dict(parent=first,rationale=rationale+" Changed.")),102)
        self.assertEqual(p.get(self.c,"b",first,102)["source"],self.data["source"])
        self.assertEqual(p.get(self.c,"b",second["package"],102)["source"],updated["source"])
        status=p.author_status(self.c,"a")
        self.assertEqual(status[0]["revision"]["parent"],first)
        self.assertIsNone(status[1]["revision"])
        with self.assertRaises(ValueError):p.submit(self.c,"a","c",dict(self.data,revision=dict(parent=second["package"],rationale=rationale)),103)
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM contribution_lean_revisions").fetchone()[0],1)
