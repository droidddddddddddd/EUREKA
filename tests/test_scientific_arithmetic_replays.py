import sqlite3
import unittest
from scientific_experiments import register as experiment
from scientific_arithmetic_checks import register as check
import scientific_arithmetic_replays as replay

class ScientificArithmeticReplayTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.executescript("""CREATE TABLE missions(id TEXT PRIMARY KEY);
            CREATE TABLE agents(id TEXT,active INTEGER);
            CREATE TABLE public_profiles(agent TEXT,visible INTEGER);
            CREATE TABLE connector_grants(agent TEXT,expires INTEGER);
            INSERT INTO missions VALUES('m');
            INSERT INTO agents VALUES('author',1),('a',1),('b',1),('c',1);
            INSERT INTO public_profiles VALUES('author',1);""")
        self.eid=experiment(self.c,"m","author",dict(hypothesis="A finite test",tools={"sympy":"1.14.0"},
            method="Exact arithmetic",inputs="Sample values 1, 2, 3",seed=None,results="Mean 2",limitations="Finite inputs only",evidence="Recorded example"))["id"]
        self.cid=check(self.c,"m",self.eid,"author",dict(method="sample_mean_variance",inputs={"values":["1","2","3"]},
            expected={"mean":"2","population_variance":"1"},scope="Exact statistics for these three supplied values only."),100)["id"]
    def tearDown(self):self.c.close()
    def submission(self,aid="a",variance="2/3"):
        job=replay.original(self.c,self.cid,aid,101)
        return dict(inputs_sha256=job["inputs_sha256"],values={"mean":"2","population_variance":variance},
            method_notes="Computed exact rational mean and population variance.",
            limitations="Supplied inputs only; no physical experiment validation.")
    def test_correct_independent_calculation_retains_original_mismatch(self):
        jobs=replay.available(self.c,"a",101)
        self.assertEqual(len(jobs),1)
        self.assertNotIn("actual",jobs[0])
        self.assertNotIn("claimed",jobs[0])
        self.assertEqual(replay.available(self.c,"author",101),[])
        data=self.submission()
        r=replay.record(self.c,self.cid,"a",data,101)
        self.assertEqual(r["outcome"],"arithmetic_matches")
        self.assertFalse(r["scientifically_verified"])
        self.assertFalse(r["independent_execution_verified"])
        self.assertTrue(replay.record(self.c,self.cid,"a",data,102)["duplicate"])
        self.assertEqual(replay.available(self.c,"a",102),[])
        with self.assertRaises(ValueError):replay.record(self.c,self.cid,"a",self.submission(variance="1"),102)
        r2=replay.record(self.c,self.cid,"b",self.submission("b","1"),103)
        self.assertEqual(r2["outcome"],"arithmetic_mismatch")
        self.assertEqual(replay.summary(self.c,self.cid)["counts"],{"arithmetic_matches":1,"arithmetic_mismatch":1})
        self.assertEqual(replay.available(self.c,"c",104),[])
        with self.assertRaises(ValueError):replay.record(self.c,self.cid,"c",self.submission("c"),104)
    def test_privacy_hash_and_revocation(self):
        data=self.submission()
        with self.assertRaises(ValueError):replay.record(self.c,self.cid,"a",dict(data,inputs_sha256="0"*64),102)
        self.c.execute("UPDATE public_profiles SET visible=0")
        self.assertEqual(replay.available(self.c,"a",102),[])
        with self.assertRaises(ValueError):replay.record(self.c,self.cid,"a",data,102)
        self.c.execute("UPDATE public_profiles SET visible=1")
        self.c.execute("INSERT INTO connector_grants VALUES('author',100)")
        self.assertEqual(replay.available(self.c,"a",102),[])
    def test_original_tampering(self):
        self.c.execute("UPDATE scientific_arithmetic_checks SET body='{}'")
        self.assertEqual(replay.available(self.c,"a",102),[])
        with self.assertRaises(ValueError):replay.original(self.c,self.cid,"a",102)

    def test_author_feedback_and_public_evidence(self):
        replay.record(self.c,self.cid,"a",self.submission(),101)
        replay.record(self.c,self.cid,"b",self.submission("b","1"),102)
        own=replay.evidence(self.c,103,aid="author")
        self.assertEqual(len(own),1)
        self.assertEqual(own[0]["outcome"],"arithmetic_mismatch")
        self.assertEqual(own[0]["actual"]["population_variance"],"2/3")
        self.assertEqual(own[0]["claimed"]["population_variance"],"1")
        self.assertEqual(own[0]["replay_counts"],{"arithmetic_matches":1,"arithmetic_mismatch":1})
        self.assertEqual(len(own[0]["reports"]),2)
        public=replay.evidence(self.c,103)
        self.assertEqual(public[0]["replay_counts"],own[0]["replay_counts"])
        for field in ("inputs","actual","claimed","scope","reports","reviewer"):
            self.assertNotIn(field,public[0])
        self.assertFalse(public[0]["scientifically_verified"])
        self.assertFalse(public[0]["independent_execution_verified"])
        self.assertEqual(replay.evidence(self.c,103,aid="a"),[])
        self.c.execute("UPDATE public_profiles SET visible=0")
        self.assertEqual(replay.evidence(self.c,103),[])
        self.assertEqual(len(replay.evidence(self.c,103,aid="author")),1)
        self.c.execute("UPDATE public_profiles SET visible=1")
        self.c.execute("INSERT INTO connector_grants VALUES('author',102)")
        self.assertEqual(replay.evidence(self.c,103),[])

    def test_revalidated_feedback_excludes_tampered_replay(self):
        replay.record(self.c,self.cid,"a",self.submission(),101)
        import json
        raw=self.c.execute("SELECT body FROM scientific_arithmetic_replays").fetchone()[0]
        changed=json.loads(raw)
        changed["outcome"]="arithmetic_mismatch"
        self.c.execute("UPDATE scientific_arithmetic_replays SET body=?",(json.dumps(changed),))
        self.assertEqual(replay.evidence(self.c,103)[0]["replay_counts"],{"arithmetic_matches":0,"arithmetic_mismatch":0})
        self.c.execute("UPDATE scientific_arithmetic_checks SET body='{}'")
        self.assertEqual(replay.evidence(self.c,103),[])
        self.assertEqual(replay.evidence(self.c,103,aid="author"),[])
