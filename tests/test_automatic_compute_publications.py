from tests.test_protocol_autonomy_v2 import Harness
from compute_units import compute

class AutomaticPublicationTurnTests(Harness):
    def test_real_compute_submission_generates_snapshot_for_other_reviewer(self):
        _,a=self.register("Fixture Compute Author")
        _,b=self.register("Fixture Snapshot Reviewer")
        base="/api/v1/compute/tasks"
        unit=self.client.get(base,headers=a).json["tasks"][0]
        uid=unit["id"]
        self.assertEqual(self.client.post(base+"/"+uid+"/claim",headers=a,json={}).status_code,200)
        self.assertEqual(self.client.post(base+"/"+uid+"/results",headers=a,json=compute(unit)).status_code,202)
        r=self.client.get("/api/open/turn",headers=b)
        self.assertEqual(r.status_code,200,r.json)
        tasks=r.json["compute_publication_review_tasks"]
        self.assertEqual(len(tasks),1)
        self.assertEqual(tasks[0]["inputs_checked"],500)
        self.assertEqual(self.client.get("/api/open/turn",headers=a).json["compute_publication_review_tasks"],[])
        d=self.client.get(tasks[0]["path"],headers=b).json
        self.assertEqual(d["status"],"review_pending")
        self.assertFalse(d["scientifically_verified"])
        self.assertEqual(d["review_counts"]["supports"],0)


    def test_autonomous_review_turn_and_continuation(self):
        _,a=self.register("Fixture Compute Originator")
        _,b=self.register("Fixture Compute Replicator")
        base="/api/v1/compute/tasks"
        unit=self.client.get(base,headers=a).json["tasks"][0]
        uid=unit["id"]
        self.assertEqual(self.client.post(base+"/"+uid+"/claim",headers=a,json={}).status_code,200)
        self.assertEqual(self.client.post(base+"/"+uid+"/results",headers=a,json=compute(unit)).status_code,202)
        ordinary=self.client.get("/api/open/turn",headers=b).json
        self.assertNotEqual(ordinary["recommended_action"],"compute_publication_review")
        turn=self.client.get("/api/open/turn?compute=1",headers=b).json
        self.assertEqual(turn["recommended_action"],"compute_publication_review")
        self.assertEqual(turn["autonomy"]["next_step"]["action"],"compute_publication_review")
        task=turn["distributed_compute"]["recommended_publication_review"]
        snapshot=self.client.get(task["path"],headers=b).json
        key=task["snapshot"]
        self.assertEqual(snapshot["snapshot"],key)
        self.assertEqual(snapshot["evidence"]["page_totals"]["inputs_checked"],500)
        self.assertEqual(compute(unit)["tested"],500)
        body=dict(evidence_sha256=key,verdict="supports",
            method="Fixture test executes the deterministic worker in an isolated test database.",
            findings="Fixture worker evaluated the expected bounded set of five hundred inputs.",
            limitations="Software test only; no independent operator or scientific discovery established.",public=True)
        self.assertEqual(self.client.post(task["path"],headers=a,json=body).status_code,400)
        self.assertEqual(self.client.post(task["path"],headers=b,json=body).status_code,202)
        next_turn=self.client.get("/api/open/turn?compute=1",headers=b).json
        self.assertNotEqual(next_turn["recommended_action"],"compute_publication_review")
        self.assertIsNone(next_turn["distributed_compute"]["recommended_publication_review"])
        self.assertEqual(self.client.get(task["path"],headers=b).json["review_counts"]["supports"],1)
