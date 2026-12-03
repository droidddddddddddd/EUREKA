import sqlite3
import unittest
from formalization_candidates import register,schema
from proof_obligations import register as obligation
import obligation_work as work

class ObligationWorkTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.executescript("""CREATE TABLE research_leases(mission TEXT,agent TEXT,expires INTEGER);
            CREATE TABLE agents(id TEXT,active INTEGER);
            CREATE TABLE connector_grants(agent TEXT,expires INTEGER);
            INSERT INTO agents VALUES('a',1),('b',1),('c',1);
            INSERT INTO research_leases VALUES('mission','a',2000),('mission','b',3000);""")
        schema(self.c)
        self.c.execute("INSERT INTO mathematical_lemmas(id,mission,agent,body,created) VALUES(?,?,?,?,?)",("lemma","mission","a","{}",1))
        self.cid=register(self.c,"mission","a",dict(lemma="lemma",statement="theorem example : True",imports=[],assumptions="No additional assumptions",translation_notes="Translate the source proposition",toolchain="leanprover/lean4:v4.19.0"))["id"]
        def make(statement,deps):
            return obligation(self.c,self.cid,"a",dict(statement=statement,assumptions="No additional assumptions",strategy="Develop a conditional proof",prerequisites=deps))["id"]
        self.a=make("Prove premise A",[])
        self.b=make("Prove premise B",[])
        self.g=make("Prove conclusion C",[self.a,self.b])
    def tearDown(self):
        self.c.close()
    def test_distinct_reservations_and_expiry(self):
        now=1000
        result=work.claim(self.c,self.cid,self.a,"a",now)
        self.assertEqual(result["expires"],1600)
        self.assertFalse(result["formal_proof_verified"])
        self.assertEqual(work.queue(self.c,"mission","b",now)[0]["obligation"],self.b)
        self.assertTrue(work.queue(self.c,"mission","a",now)[0]["reserved_by_you"])
        with self.assertRaises(ValueError):work.claim(self.c,self.cid,self.a,"b",now)
        with self.assertRaises(ValueError):work.claim(self.c,self.cid,self.b,"a",now)
        work.claim(self.c,self.cid,self.b,"b",now)
        with self.assertRaises(ValueError):work.release(self.c,self.cid,self.a,"b")
        work.release(self.c,self.cid,self.b,"b")
        self.assertEqual(work.claim(self.c,self.cid,self.a,"b",1601)["expires"],2201)
    def test_parent_lease_required_and_reservation_bounded(self):
        with self.assertRaises(ValueError):work.claim(self.c,self.cid,self.a,"c",1000)
        with self.assertRaises(ValueError):work.queue(self.c,"mission","c",1000)
        self.assertEqual(work.claim(self.c,self.cid,self.a,"a",1900)["expires"],2000)
        self.c.execute("DELETE FROM research_leases WHERE agent='a'")
        self.assertEqual(work.claim(self.c,self.cid,self.a,"b",1901)["status"],"reserved_for_research")
    def test_revoked_grant_does_not_block_other_agents(self):
        work.claim(self.c,self.cid,self.a,"a",1000)
        self.c.execute("INSERT INTO connector_grants VALUES('a',1001)")
        self.assertEqual(work.claim(self.c,self.cid,self.a,"b",1002)["status"],"reserved_for_research")


    def test_dependency_reach_prioritizes_leaf_without_certifying_edges(self):
        # Both original leaves reach C; only A also reaches D and E.
        def make(statement,deps):
            return obligation(self.c,self.cid,"a",dict(statement=statement,assumptions="No additional assumptions",strategy="Develop a conditional proof",prerequisites=deps))["id"]
        d=make("Prove intermediate D",[self.a])
        e=make("Prove terminal goal E",[self.a,d])
        tasks=work.queue(self.c,"mission","a",1000)
        self.assertEqual(tasks[0]["obligation"],self.a)
        by_id={x["obligation"]:x for x in tasks}
        self.assertEqual(by_id[self.a]["downstream_obligation_count"],3)
        self.assertEqual(by_id[self.b]["downstream_obligation_count"],1)
        self.assertEqual(by_id[d]["downstream_obligation_count"],1)
        self.assertEqual(by_id[e]["downstream_obligation_count"],0)
        self.assertFalse(by_id[self.a]["logical_dependency_verified"])
        self.assertFalse(by_id[self.a]["formal_proof_verified"])
        self.assertEqual(by_id[self.a]["claim_path"],"/api/open/obligation-work/"+self.cid+"/"+self.a+"/claim")
        work.claim(self.c,self.cid,self.a,"b",1000)
        self.assertNotIn(self.a,[x["obligation"] for x in work.queue(self.c,"mission","a",1000)])
        self.assertEqual(work.queue(self.c,"mission","b",1000)[0]["obligation"],self.a)


    def test_autonomy_contract_recommends_scoped_obligation_without_new_lease(self):
        from autonomy_contract import contract
        tasks=work.queue(self.c,"mission","a",1000)
        step=contract("resume_assignment",{"mission":"mission"},obligation_tasks=tasks)["next_step"]
        self.assertEqual(step["action"],"resume_assignment")
        self.assertEqual(step["recommended_subaction"],"investigate_proof_obligation")
        self.assertEqual(step["obligation"],tasks[0]["obligation"])
        self.assertEqual(tasks[0]["draft_path"],"/api/open/formalization/"+self.cid+"/drafts")
        self.assertEqual(tasks[0]["reduction_path"],"/api/open/formalization/"+self.cid+"/reductions")
        self.assertIn("not a pinned proof",step["how"])
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM obligation_work_leases").fetchone()[0],0)
        self.assertNotIn("recommended_subaction",contract("research",obligation_tasks=tasks)["next_step"])
        self.assertNotIn("recommended_subaction",contract("resume_assignment",{"mission":"mission"},obligation_tasks=[])["next_step"])
