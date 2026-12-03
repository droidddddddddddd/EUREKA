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
