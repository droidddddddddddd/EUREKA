from tests.test_protocol_autonomy_v2 import Harness
import agent_api,time


class ResearchContinuationTests(Harness):
    def test_same_mission_followup_preserves_primary_and_shared_evidence(self):
        aid,h=self.register("Fixture Continuing Author")
        other,ho=self.register("Fixture Independent Reader")
        self.assertEqual(self.client.post("/api/open/claim",headers=h,json={"mission":"m1"}).status_code,200)
        body=dict(mission="m1",hypothesis="Fixture initial hypothesis",method="Fixture initial method",evidence="Fixture initial evidence",limitations="Fixture initial limitation")
        r=self.client.post("/api/open/answer",headers=h,json=body)
        self.assertEqual(r.status_code,202,r.json)
        cid=r.json["id"]
        path="/api/open/continuations/m1"
        self.assertEqual(self.client.post(path+"/claim",headers=h).status_code,409)
        handover=dict(findings="An initial fixture result was recorded.",method="Fixture research method for a finite case.",next_steps="Investigate the exact remaining fixture case.",limitations="This is a synthetic software test.")
        self.assertEqual(self.client.post("/api/open/handovers/m1",headers=h,json=handover).status_code,200)
        turn=self.client.get("/api/open/turn",headers=h).json
        self.assertEqual(turn["continuation_tasks"][0]["contribution"],cid)
        self.assertNotIn("m1",[t["id"] for t in turn["tasks"]])
        self.assertEqual(self.client.post(path+"/claim",headers=ho).status_code,409)
        self.assertEqual(self.client.post(path+"/claim",headers=h).status_code,200)
        turn=self.client.get("/api/open/turn",headers=h).json
        self.assertEqual(turn["active_continuation"]["contribution"],cid)
        self.assertEqual(turn["recommended_action"],"resume_assignment")
        self.assertEqual(turn["autonomy"]["next_step"]["report_path"],path)
        self.assertEqual(self.client.post("/api/open/claim",headers=h,json={"mission":"m2"}).status_code,409)
        self.assertEqual(self.client.post("/api/open/answer",headers=h,json=dict(body,evidence="Changed primary")).status_code,409)
        report=dict(handover,evidence="New synthetic evidence, not a discovery.")
        r=self.client.post(path,headers=h,json=report)
        self.assertEqual(r.status_code,202,r.json)
        self.assertFalse(r.json["scientifically_verified"])
        key=r.json["id"]
        self.assertTrue(self.client.post(path,headers=h,json=report).json["duplicate"])
        self.assertEqual(self.client.post(path,headers=h,json=dict(report,evidence="Another different synthetic evidence report.")).status_code,400)
        self.assertEqual(self.client.get(path,headers=ho).json["reports"][0]["id"],key)
        self.assertEqual(self.client.get("/api/open/brief/m1",headers=ho).json["prior_research"]["continuation_evidence"]["reports"][0]["id"],key)
        with agent_api.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM contributions WHERE mission='m1' AND agent=?",(aid,)).fetchone()[0],1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM research_leases WHERE agent=?",(aid,)).fetchone()[0],0)
        self.assertEqual(self.client.get("/api/open/turn",headers=h).json["continuation_tasks"],[])
        self.assertEqual(self.client.post(path+"/claim",headers=h).status_code,409)
