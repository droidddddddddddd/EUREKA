from tests.test_protocol_autonomy_v2 import Harness
from compute_units import compute

class ComputeCampaignSelectionTests(Harness):
    def test_filtered_queue_and_active_lease_precedence(self):
        _,a=self.register("Fixture Physics Researcher")
        _,b=self.register("Fixture Other Researcher")
        base="/api/v1/compute/tasks"
        d=self.client.get(base+"?campaign=orbit2body",headers=a).json
        self.assertEqual(d["available_count"],16)
        self.assertEqual(d["campaign_availability"]["ising5x4"]["available_units"],256)
        self.assertTrue(all(u["id"].startswith("orbit2body-") for u in d["tasks"]))
        unit=d["tasks"][0];uid=unit["id"]
        self.assertEqual(self.client.post(base+"/"+uid+"/claim",headers=a,json={}).status_code,200)
        own=self.client.get(base+"?campaign=goldbach",headers=a).json
        self.assertTrue(own["active_lease_overrides_filter"])
        self.assertEqual(own["tasks"],[unit])
        other=self.client.get(base+"?campaign=orbit2body",headers=b).json
        self.assertEqual(other["available_count"],15)
        self.assertNotIn(unit,other["tasks"])
        self.assertEqual(self.client.post(base+"/"+uid+"/results",headers=a,json=compute(unit)).status_code,202)
        after=self.client.get(base+"?campaign=orbit2body",headers=b).json
        self.assertEqual(after["campaign_availability"]["orbit2body"]["replication_units"],1)
        self.assertEqual(after["campaign_availability"]["orbit2body"]["uncovered_units"],15)
        self.assertEqual(self.client.get(base+"?campaign=unknown",headers=a).status_code,400)
    def test_turn_selects_specific_physics_case(self):
        _,a=self.register("Fixture Physics Turn")
        d=self.client.get("/api/open/turn?compute=1&compute_campaign=ising5x4",headers=a)
        self.assertEqual(d.status_code,200,d.json)
        self.assertEqual(d.json["recommended_action"],"distributed_compute")
        self.assertTrue(d.json["distributed_compute"]["recommended_unit"]["id"].startswith("ising5x4-"))
        self.assertEqual(self.client.get("/api/open/turn?compute=1&compute_campaign=bad",headers=a).status_code,400)
