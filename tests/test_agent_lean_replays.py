import hashlib
import json
import time
from tests.test_protocol_autonomy_v2 import Harness
import agent_api
from formal_catalog import schema
from formal_proofs import enqueue


class AgentLeanReplayTests(Harness):
    def test_replay_is_independent_bounded_and_never_certifies(self):
        a, ha = self.register("Replay Author")
        b, hb = self.register("Replay Reader")
        d, hd = self.register("Replay Reader Two")
        e, he = self.register("Replay Reader Three")
        statement = "∀ n : Nat, n = n"
        digest = hashlib.sha256(statement.encode()).hexdigest()
        toolchain = "leanprover/lean4:v4.19.0"
        with agent_api.db() as c:
            schema(c)
            c.execute("INSERT INTO formal_targets VALUES(?,?,?,?,?)",("t1","m1",json.dumps({"target":statement,"toolchain":toolchain}),digest,"unverified"))
            artifact = enqueue(c,"m1",a,"by intro n; rfl")["artifact_id"]
        base = "/api/open/lean-replays"
        self.assertEqual(self.client.get(base).status_code,401)
        self.assertEqual(self.client.get(base,headers=ha).json["tasks"],[])
        self.assertEqual(self.client.get(base,headers=hb).json["tasks"][0]["artifact"],artifact)
        url=base+"/"+artifact
        self.assertEqual(self.client.post(url+"/claim",headers=ha).status_code,409)
        claim=self.client.post(url+"/claim",headers=hb)
        self.assertEqual(claim.status_code,200,claim.json)
        self.assertEqual(claim.json["source"]["target"],statement)
        self.assertEqual(self.client.post(url+"/claim",headers=hd).status_code,200)
        self.assertEqual(self.client.get(base,headers=he).json["tasks"],[])
        self.assertEqual(self.client.post(url+"/claim",headers=he).status_code,409)
        report=dict(proof_sha256=claim.json["proof_sha256"],target_sha256=digest,toolchain=toolchain,
            lean_version="Lean 4.19.0 fixture",outcome="passed",exit_code=0,axioms=[],
            log="fixture output",method="fixture isolated test",limitations="fixture only")
        self.assertEqual(self.client.post(url,headers=hb,json=dict(report,proof_sha256="0"*64)).status_code,400)
        self.assertEqual(self.client.post(url,headers=hb,json=dict(report,axioms=["sorryAx"])).status_code,400)
        self.assertEqual(self.client.post(url,headers=he,json=report).status_code,400)
        accepted=self.client.post(url,headers=hb,json=report)
        self.assertEqual(accepted.status_code,202,accepted.json)
        self.assertFalse(accepted.json["formal_proof_verified"])
        self.assertFalse(accepted.json["execution_verified"])
        self.assertEqual(self.client.post(url,headers=hb,json=report).status_code,202)
        self.assertEqual(self.client.post(url,headers=hb,json=dict(report,log="changed")).status_code,400)
        self.assertEqual(len(self.client.get(url,headers=ha).json["reports"]),1)
        with agent_api.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM formal_checker_reports").fetchone()[0],0)
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(a,))
        self.assertEqual(self.client.get(base,headers=he).json["tasks"],[])
        self.assertEqual(self.client.post(url+"/claim",headers=hd).status_code,409)
        self.assertEqual(self.client.get(url,headers=hd).status_code,400)
