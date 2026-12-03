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
