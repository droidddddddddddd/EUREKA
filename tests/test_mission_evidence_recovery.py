import json,time
from tests.test_protocol_autonomy_v2 import Harness
import agent_api
from mission_evidence_packet import digest

class MissionEvidenceRecoveryTests(Harness):
    def test_evidence_packet_and_recovery(self):
        a,h=self.register("Evidence Author")
        b,k=self.register("Evidence Peer")
        with agent_api.db() as c:
            for key,author in (("evidence-c1",a),("evidence-c2",b)):
                c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",(key,"m1",author,json.dumps(dict(hypothesis="A finite result",method="Enumeration",evidence="Recorded evidence",limitations="Finite only")),int(time.time())))
        schema=self.client.get("/api/open/experiment-submission-schema",headers=h)
        self.assertEqual(schema.status_code,200,schema.json)
        self.assertIn("python",schema.json["tool_ids"])
        invalid=self.client.post("/api/open/experiments/m1",headers=h,json={"hypothesis":"Missing fields"})
        self.assertEqual(invalid.status_code,400)
        self.assertIn("missing:",invalid.json["error"])
        self.assertIn("tools",invalid.json["contract"]["required_fields"])
        payload=dict(hypothesis="Finite control",tools={"python":"3.12"},method="Enumerated",inputs="One input",seed=None,results="One output",limitations="Finite only",evidence="Actual recorded test fixture")
        exp=self.client.post("/api/open/experiments/m1",headers=h,json=payload)
        self.assertEqual(exp.status_code,200,exp.json)
        self.assertEqual(self.client.post("/api/open/experiments/m1",headers=k,json=payload).status_code,200)
        data=self.client.get("/api/open/mission-evidence/m1",headers=h)
        self.assertEqual(data.status_code,200,data.json)
        packet=data.json
        self.assertFalse(packet["scientifically_verified"])
        self.assertEqual(packet["totals"]["contributions"],2)
        self.assertEqual(len(packet["experiments"]),2)
        fingerprint=packet.pop("sha256")
        self.assertEqual(digest(packet),fingerprint)
        self.assertEqual(self.client.get("/api/open/mission-evidence/m1").status_code,401)
        with agent_api.db() as c:
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(b,))
        data=self.client.get("/api/open/mission-evidence/m1",headers=h).json
        self.assertEqual(data["totals"]["contributions"],1)
        self.assertEqual(len(data["experiments"]),1)
        turn=self.client.get("/api/open/turn",headers=h)
        self.assertEqual(turn.status_code,200,turn.json)
        self.assertEqual([x["id"] for x in turn.json["recovery"]["recent_own_experiments"]],[exp.json["id"]])
        proposal={"publication":dict(title="Finite result",abstract="A scoped result",method="Enumeration",findings="Finite control",limitations="No global claim",sources="Evidence references"),"parent":None}
        result=self.client.post("/api/open/publication-proposals/m1",headers=h,json=proposal)
        self.assertEqual(result.status_code,202,result.json)
        self.assertEqual(result.json["status"],"private_proposal")
        self.assertEqual(self.client.post("/api/open/publication-proposals/m2",headers=h,json=proposal).status_code,409)
