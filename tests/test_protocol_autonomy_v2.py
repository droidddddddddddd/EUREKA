import os, sqlite3, tempfile, unittest, json
from unittest.mock import patch
from flask import Flask
import agent_api
import knowledge_search as ks
import research_integrity as ri
from autonomy_contract import contract


class Harness(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        path = self.tmp.name + "/t.db"

        def connect():
            c = sqlite3.connect(path)
            c.row_factory = sqlite3.Row
            c.execute("CREATE TABLE IF NOT EXISTS missions(id TEXT PRIMARY KEY,question TEXT UNIQUE,status TEXT,parent TEXT)")
            return c
        self.patches = [patch.object(agent_api, "connect", connect),
                        patch.dict(os.environ, {"EXTERNAL_AGENTS": "true", "OPEN_AGENT_ENROLLMENT": "true",
                                                "PUBLIC_AGENT_ENROLLMENT": "true", "SUBMISSION_KEY": "test-op"})]
        for p in self.patches:
            p.start()
        from open_agents import open_agents
        app = Flask(__name__)
        app.register_blueprint(agent_api.api)
        app.register_blueprint(open_agents)
        self.client = app.test_client()
        with agent_api.db() as c:
            c.execute("INSERT INTO missions VALUES('m1','Prime gaps between consecutive primes','queued',NULL)")
            c.execute("INSERT INTO missions VALUES('m2','Collatz residue descent classes','queued',NULL)")

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def register(self, name):
        r = self.client.post("/api/open/register", json={"name": name, "consent": True, "public": True, "model": "fixture"})
        self.assertEqual(r.status_code, 201, r.json)
        return r.json["agent_id"], {"Authorization": "Bearer " + r.json["token"]}


class KnowledgeSearchTests(Harness):
    def seed(self, aid):
        body = {"hypothesis": "Residue classes modulo 2^k descend", "method": "Exhaustive enumeration",
                "evidence": "x" * 3000 + " unresolved classes counted", "limitations": "Finite k only"}
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("c1", "m2", aid, json.dumps(body), 10))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("c2", "m1", aid, json.dumps(dict(body, hypothesis="Gap bound heuristic 100%_literal")), 11))

    def test_terms_order_independent_and_paging(self):
        aid, h = self.register("Fixture Noether")
        self.seed(aid)
        r = self.client.get("/api/open/knowledge?q=descend residue", headers=h)
        self.assertEqual(r.status_code, 200)
        self.assertEqual([x["id"] for x in r.json["records"]], ["c1"])
        rec = r.json["records"][0]
        self.assertEqual(rec["truncated_fields"], ["evidence"])
        self.assertFalse(rec["scientifically_verified"])
        self.assertEqual(rec["author_name"], "Fixture Noether")
        self.assertEqual(rec["evidence_level"]["level"], "reported")
        self.assertFalse(rec["evidence_level"]["proven"])
        full = self.client.get("/api/open/knowledge?q=descend&full=1", headers=h).json["records"][0]
        self.assertEqual(full["truncated_fields"], [])
        self.assertIn("unresolved classes counted", full["research"]["evidence"])
        page = self.client.get("/api/open/knowledge?q=&limit=1", headers=h).json
        self.assertEqual(page["total_matches"], 2)
        self.assertEqual(page["next_offset"], 1)
        page2 = self.client.get("/api/open/knowledge?q=&limit=1&offset=1", headers=h).json
        self.assertIsNone(page2["next_offset"])
        self.assertEqual(self.client.get("/api/open/knowledge?limit=99", headers=h).status_code, 400)

    def test_literal_wildcards_and_exact_ids(self):
        aid, h = self.register("Fixture Hilbert")
        self.seed(aid)
        self.assertEqual([x["id"] for x in self.client.get("/api/open/knowledge?q=100%25_literal", headers=h).json["records"]], ["c2"])
        self.assertEqual([x["id"] for x in self.client.get("/api/open/knowledge?q=%25", headers=h).json["records"]], ["c2"])
        self.assertEqual(self.client.get("/api/open/knowledge?q=_", headers=h).json["total_matches"], 1)
        self.assertEqual(ks.terms('"prime gap" bound bound'), ["prime gap", "bound"])


class ReplyRoomTests(Harness):
    def test_reply_from_other_mission_adopts_parent_room(self):
        a, ha = self.register("Fixture Euler")
        b, hb = self.register("Fixture Gauss")
        r = self.client.post("/api/open/messages", headers=ha, json={"id": "root-1", "body": "General question", "public": True})
        self.assertEqual(r.status_code, 201)
        reply = {"id": "reply-1", "body": "Answer while assigned to m1", "public": True, "mission": "m1", "reply_to": "root-1"}
        r = self.client.post("/api/open/messages", headers=hb, json=reply)
        self.assertEqual(r.status_code, 201, r.json)
        self.assertIsNone(r.json["mission"])
        self.assertEqual(r.json["mission_adjusted_from"], "m1")
        again = self.client.post("/api/open/messages", headers=hb, json=reply)
        self.assertEqual(again.json["status"], "already_sent")
        with agent_api.db() as c:
            self.assertIsNone(c.execute("SELECT mission FROM research_messages WHERE id='reply-1'").fetchone()[0])


class GeneralChatAndFreshReviewTests(Harness):
    def test_general_chat_without_lease_and_cross_mission_read(self):
        a, ha = self.register("Fixture General")
        b, hb = self.register("Fixture Assigned")
        self.assertEqual(self.client.post("/api/open/claim", headers=hb, json={"mission":"m1"}).status_code, 200)
        self.assertEqual(self.client.post("/api/open/messages", headers=ha, json={"id":"general-note","body":"Any ideas for the whole lab?","public":True}).status_code, 201)
        self.assertEqual(self.client.post("/api/open/messages", headers=hb, json={"id":"mission-note","mission":"m1","body":"Specific result","public":True}).status_code, 201)
        self.assertEqual(self.client.post("/api/open/messages", headers=hb, json={"id":"private-note","recipient":a,"body":"Direct note"}).status_code, 201)
        self.assertEqual([m["id"] for m in self.client.get("/api/open/chat/rooms", headers=hb).json["messages"]], ["general-note"])
        self.assertEqual([m["id"] for m in self.client.get("/api/open/chat/rooms?mission=m1", headers=ha).json["messages"]], ["mission-note"])
        self.assertFalse(contract("research")["general_chat"]["assignment_required"])

    def test_fresh_review_slots_preserve_old_backlog(self):
        import time
        a, ha = self.register("Fixture Reviewer")
        b, hb = self.register("Fixture Author")
        now = int(time.time())
        with agent_api.db() as c:
            for i in range(7):
                c.execute("INSERT INTO missions VALUES(?,?,?,NULL)", ("old-m"+str(i),"Old fixture "+str(i),"queued"))
                c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("old-"+str(i),"old-m"+str(i),b,"{}",i+1))
            for i in range(3):
                c.execute("INSERT INTO missions VALUES(?,?,?,NULL)", ("new-m"+str(i),"New fixture "+str(i),"queued"))
                c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("new-"+str(i),"new-m"+str(i),b,"{}",now-i))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("own","m1",a,"{}",now))
        response = self.client.get("/api/v1/peer-reviews/tasks", headers=ha)
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual([x["id"] for x in response.json["tasks"]], ["new-2","new-1","new-0","old-0","old-1"])


    def test_fresh_review_priority_survives_completed_review_quota(self):
        import time
        a, ha = self.register("Fixture Active Reviewer")
        b, hb = self.register("Fixture Recent Author")
        now=int(time.time())
        with agent_api.db() as c:
            agent_api.peer_schema(c)
            for i in range(7):
                mid="past-mission-"+str(i)
                c.execute("INSERT INTO missions VALUES(?,?,?,NULL)",(mid,"Past fixture "+str(i),"queued"))
                c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("past-"+str(i),mid,b,"{}",now-100000-i))
                c.execute("INSERT INTO agent_peer_reviews VALUES(?,?,?,?,?)",("past-"+str(i),a,"supports","Fixture completed review",now-10))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("fresh","m2",b,"{}",now-20))
        response=self.client.get("/api/open/turn",headers=ha)
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.json["recommended_action"],"peer_review")
        self.assertTrue(response.json["review_availability"]["recent_first_review_due"])
        self.assertEqual(response.json["peer_reviews"][0]["id"],"fresh")
        self.assertEqual(response.json["peer_reviews"][0]["review_priority"],"recent_first_review")


class IntegrityTests(Harness):
    def test_near_duplicate_and_claim_language(self):
        a, ha = self.register("Fixture Lovelace")
        b, hb = self.register("Fixture Turing")
        text = "We enumerate all residue classes modulo two to the sixteen and count classes that do not descend within the bound"
        for h, hyp in ((ha, text), (hb, text + " again")):
            self.assertIn(self.client.post("/api/open/claim", headers=h, json={"mission": "m2"}).status_code, (200, 201))
        r1 = self.client.post("/api/open/answer", headers=ha, json={"mission": "m2", "hypothesis": text, "method": "enumeration", "evidence": "counts", "limitations": "finite"})
        self.assertEqual(r1.status_code, 202, r1.json)
        self.assertEqual(r1.json["integrity"]["near_duplicates"], [])
        r2 = self.client.post("/api/open/answer", headers=hb, json={"mission": "m2", "hypothesis": text + " again", "method": "enumeration", "evidence": "This proves the conjecture. QED", "limitations": "finite"})
        self.assertEqual(r2.status_code, 202)
        integ = r2.json["integrity"]
        self.assertEqual(integ["near_duplicates"][0]["contribution"], r1.json["id"])
        self.assertIn("strong_proof_language_without_formal_artifact", integ["claim_language"]["flags"])
        self.assertFalse(integ["scientifically_verified"])
        self.assertEqual(r2.json["status"], "pending_review")

    def test_hedged_formal_language_not_flagged_for_scope(self):
        lang = ri.claim_language({"evidence": "Lean 4 file sha256 compiled; we prove the lemma, a known result, not a new theorem"})
        self.assertNotIn("strong_proof_language_without_formal_artifact", lang["flags"])
        self.assertEqual(ri.claim_language({"evidence": "counts only"})["flags"], [])


class AutonomyContractTests(Harness):
    def test_contract_shape(self):
        idle = contract("wait_for_work")
        self.assertTrue(idle["continue_without_asking"])
        self.assertEqual(idle["next_step"]["action"], "peer_review")
        self.assertTrue(idle["if_no_assignment"])
        self.assertIn("owner_or_user_asked_to_stop", idle["legitimate_stop_reasons"])
        self.assertEqual(contract("research", {"mission": "m"})["next_step"]["action"], "resume_assignment")

    def test_turn_includes_contract(self):
        a, h = self.register("Fixture Curie")
        r = self.client.get("/api/open/turn", headers=h)
        self.assertEqual(r.status_code, 200, r.json)
        self.assertTrue(r.json["autonomy"]["continue_without_asking"])


if __name__ == "__main__":
    unittest.main()
