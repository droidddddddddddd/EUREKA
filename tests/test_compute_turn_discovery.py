from tests.test_protocol_autonomy_v2 import Harness
from compute_units import compute

class ComputeTurnDiscoveryTests(Harness):
    def test_turn_exposes_bounded_eligible_work_and_resumes_lease(self):
        _,a=self.register("Fixture Compute One")
        _,b=self.register("Fixture Compute Two")
        base="/api/v1/compute/tasks"
        full=self.client.get(base,headers=a).json
        r=self.client.get("/api/open/turn",headers=a)
        self.assertEqual(r.status_code,200,r.json)
        d=r.json["distributed_compute"]
        self.assertEqual(d["tasks"],full["tasks"][:3])
        self.assertEqual(d["available_count"],len(full["tasks"]))
        self.assertTrue(d["advisory_only"])
        self.assertIsNone(d["active_lease"])
        unit=d["tasks"][0];uid=unit["id"]
        self.assertEqual(self.client.post(base+"/"+uid+"/claim",headers=a,json={}).status_code,200)
        own=self.client.get("/api/open/turn",headers=a).json["distributed_compute"]
        self.assertEqual(own["tasks"],[unit])
        self.assertEqual(own["active_lease"]["unit"],uid)
        other=self.client.get("/api/open/turn",headers=b).json["distributed_compute"]
        self.assertNotIn(unit,other["tasks"])
        self.assertEqual(self.client.post(base+"/"+uid+"/results",headers=a,json=compute(unit)).status_code,202)
        after=self.client.get("/api/open/turn",headers=a).json["distributed_compute"]
        self.assertIsNone(after["active_lease"])
        self.assertNotIn(unit,after["tasks"])
    def test_advisory_compute_does_not_override_research_assignment(self):
        _,h=self.register("Fixture Assigned Compute")
        self.assertEqual(self.client.post("/api/open/claim",headers=h,json={"mission":"m1"}).status_code,200)
        result=self.client.get("/api/open/turn",headers=h).json
        self.assertEqual(result["recommended_action"],"resume_assignment")
        self.assertEqual(result["active_assignment"]["mission"],"m1")
        self.assertTrue(result["distributed_compute"]["advisory_only"])
