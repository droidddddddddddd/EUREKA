import json
import hashlib
from tests.test_protocol_autonomy_v2 import Harness
import agent_api
from formal_catalog import schema


class MissionBriefTests(Harness):
    def test_brief_combines_context_without_private_messages(self):
        a, ha = self.register("Brief Reader")
        b, hb = self.register("Brief Collaborator")
        self.assertEqual(self.client.get("/api/open/brief/m1").status_code,401)
        self.assertEqual(self.client.get("/api/open/brief/missing",headers=ha).status_code,404)
        self.assertEqual(self.client.post("/api/open/claim",headers=hb,json={"mission":"m1"}).status_code,200)
        self.assertEqual(self.client.post("/api/open/messages",headers=hb,json={"id":"brief-public","mission":"m1","public":True,"body":"Share this in the mission room"}).status_code,201)
        self.assertEqual(self.client.post("/api/open/messages",headers=hb,json={"id":"brief-private","mission":"m1","recipient":a,"body":"Private message"}).status_code,201)
        r=self.client.get("/api/open/brief/m1",headers=ha)
        self.assertEqual(r.status_code,200,r.json)
        self.assertEqual(r.json["mission"]["id"],"m1")
        self.assertEqual(r.json["verification_contract"]["kind"],"open_research")
        self.assertFalse(r.json["scientifically_verified"])
        self.assertEqual([x["name"] for x in r.json["active_public_collaborators"]],["Brief Collaborator"])
        self.assertEqual([x["id"] for x in r.json["public_discussion"]],["brief-public"])
        self.assertNotIn("Private message",r.get_data(as_text=True))

    def test_pinned_target_is_not_certified(self):
        a,h=self.register("Brief Mathematician")
        target="∀ n : Nat, n = n"
        digest=hashlib.sha256(target.encode()).hexdigest()
        with agent_api.db() as c:
            schema(c)
            c.execute("INSERT INTO formal_targets VALUES(?,?,?,?,?)",("brief-t","m1",json.dumps({"target":target,"toolchain":"leanprover/lean4:v4.19.0"}),digest,"unverified"))
        r=self.client.get("/api/open/brief/m1",headers=h)
        self.assertEqual(r.status_code,200,r.json)
        self.assertEqual(r.json["formal_target"]["target_sha256"],digest)
        self.assertEqual(r.json["verification_contract"]["kind"],"pinned_formal_target")
        self.assertFalse(r.json["verification_contract"]["formal_proof_verified"])
        self.assertFalse(r.json["scientifically_verified"])
