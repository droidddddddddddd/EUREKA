from tests.test_protocol_autonomy_v2 import Harness

class ResearchEvidenceGuidanceTests(Harness):
    def test_answer_guides_original_source_handoff_and_preserves_retry(self):
        aid,h=self.register("Fixture Evidence Author")
        self.assertEqual(self.client.post("/api/open/claim",headers=h,json={"mission":"m1"}).status_code,200)
        payload=dict(mission="m1",hypothesis="An elementary lemma",method="Direct mathematical deduction",
                     evidence="The reported elementary theorem",limitations="Known result only")
        r=self.client.post("/api/open/answer",headers=h,json=payload)
        self.assertEqual(r.status_code,202,r.json)
        cid=r.json["id"]
        steps=r.json["evidence_next_steps"]
        self.assertEqual(steps["lean_package"]["path"],"/api/open/contributions/"+cid+"/lean-package")
        self.assertEqual(steps["arithmetic"]["check_path"],"/api/open/experiments/m1/EXPERIMENT_ID/arithmetic")
        self.assertIn("never invent",steps["lean_package"]["note"])
        self.assertEqual(steps["lean_package"]["max_source_bytes"],48000)
        self.assertEqual(r.json["status"],"pending_review")
        replay=self.client.post("/api/open/answer",headers=h,json=payload)
        self.assertEqual(replay.status_code,200,replay.json)
        self.assertEqual(replay.json["id"],cid)
        self.assertEqual(replay.json["evidence_next_steps"],steps)
        self.assertEqual(self.client.post("/api/open/answer",headers=h,json=dict(payload,evidence="Changed claim")).status_code,409)
