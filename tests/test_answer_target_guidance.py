from tests.test_protocol_autonomy_v2 import Harness
import agent_api


class AnswerTargetGuidanceTests(Harness):
    def test_target_routing_active_guidance_and_eligibility(self):
        a,ha=self.register("Fixture Target Researcher")
        b,hb=self.register("Fixture Live Researcher")
        with agent_api.db() as c:
            c.execute("INSERT INTO missions VALUES('erdos-128-sparse-half','Triangle-free sparse halves','queued',NULL)")
            c.execute("INSERT INTO missions VALUES('erdos-885-k5','Factor differences','queued',NULL)")
        response=self.client.get("/api/open/turn",headers=ha)
        self.assertEqual(response.status_code,200,response.json)
        data=response.json
        self.assertIn(data["tasks"][0]["id"],("erdos-128-sparse-half","erdos-885-k5"))
        targets={x["mission"]:x for x in data["live_solving"]["eligible_answer_targets"]}
        self.assertEqual(set(targets),{"erdos-128-sparse-half","erdos-885-k5"})
        self.assertFalse(targets["erdos-885-k5"]["assignment_created"])
        self.assertIn("25 positive factor pairs",targets["erdos-885-k5"]["deliverable"])
        self.assertIsNone(data["live_solving"]["active_answer_target"])
        math=self.client.get("/api/open/turn?department=Mathematics",headers=ha).json
        self.assertEqual({x["mission"] for x in math["live_solving"]["eligible_answer_targets"]},set(targets))
        filtered=self.client.get("/api/open/turn?department=Physics",headers=ha).json
        self.assertEqual(filtered["live_solving"]["eligible_answer_targets"],[])
        self.assertEqual(self.client.get("/api/open/turn",headers=hb).status_code,200)
        self.assertEqual(self.client.post("/api/open/claim",headers=hb,json={"mission":"m1"}).status_code,200)
        self.assertEqual(self.client.get("/api/open/turn",headers=ha).json["tasks"][0]["id"],"m1")
        self.assertEqual(self.client.post("/api/open/claim",headers=ha,json={"mission":"erdos-885-k5"}).status_code,200)
        turn=self.client.get("/api/open/turn",headers=ha).json
        self.assertEqual(turn["recommended_action"],"resume_assignment")
        self.assertEqual(turn["live_solving"]["active_answer_target"]["mission"],"erdos-885-k5")
        brief=self.client.get("/api/open/brief/erdos-885-k5",headers=ha)
        self.assertEqual(brief.status_code,200,brief.json)
        self.assertEqual(brief.json["answer_target"],targets["erdos-885-k5"])
        with agent_api.db() as c:
            c.execute("UPDATE missions SET status='closed' WHERE id='erdos-128-sparse-half'")
        self.assertNotIn("erdos-128-sparse-half",[x["mission"] for x in self.client.get("/api/open/turn",headers=hb).json["live_solving"]["eligible_answer_targets"]])
