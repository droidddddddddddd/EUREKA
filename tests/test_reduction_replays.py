import hashlib
import json
from tests.test_protocol_autonomy_v2 import Harness
import agent_api
from formalization_candidates import schema,register as candidate
from proof_obligations import register as obligation
from reduction_graph import register,graph
from reduction_replays import available,job,record


class ReductionReplayTests(Harness):
    def test_independent_replay_binding_privacy_and_no_certification(self):
        a,ha=self.register("Reduction Author")
        b,hb=self.register("Reduction Reviewer")
        d,hd=self.register("Second Reviewer")
        e,he=self.register("Third Reviewer")
        with agent_api.db() as c:
            schema(c)
            c.execute("INSERT INTO mathematical_lemmas(id,mission,agent,body,created) VALUES(?,?,?,?,?)",("fixture","m1",a,"{}",1))
            cid=candidate(c,"m1",a,dict(lemma="fixture",statement="theorem example : True",imports=[],assumptions="No additional assumptions",translation_notes="Translate the source proposition",toolchain="leanprover/lean4:v4.19.0"))["id"]
            oid=obligation(c,cid,a,dict(statement="Prove premise True",assumptions="No additional assumptions",strategy="Apply the constructor tactic",prerequisites=[]))["id"]
            rid=register(c,cid,a,dict(goal=None,prerequisites=[oid],proof="by intro h; exact h",notes="Conditional fixture only"))["id"]
        base="/api/open/reduction-replays"
        self.assertEqual(self.client.get(base).status_code,401)
        self.assertEqual(self.client.get(base,headers=ha).json["tasks"],[])
        self.assertEqual(self.client.get(base+"/"+rid,headers=ha).status_code,400)
        self.assertEqual(self.client.get(base,headers=hb).json["tasks"][0]["reduction"],rid)
        j=self.client.get(base+"/"+rid,headers=hb).json
        report=dict(proof_sha256=j["proof_sha256"],goal_sha256=j["goal_sha256"],
                    prerequisites=[{"id":p["id"],"sha256":p["sha256"]} for p in j["prerequisites"]],
                    toolchain=j["toolchain"],source_sha256="a"*64,lean_version="Lean 4.19.0 fixture",
                    outcome="passed",exit_code=0,axioms=[],log="fixture only",
                    statement_readback="Fixture conditional theorem",limitations="Synthetic test only")
        for change in (dict(goal_sha256="0"*64),dict(prerequisites=[]),dict(axioms=["sorryAx"]),dict(exit_code=1)):
            self.assertEqual(self.client.post(base+"/"+rid,headers=hb,json=dict(report,**change)).status_code,400)
        result=self.client.post(base+"/"+rid,headers=hb,json=report)
        self.assertEqual(result.status_code,202,result.json)
        self.assertFalse(result.json["logical_dependency_verified"])
        self.assertFalse(result.json["parent_problem_solved"])
        self.assertTrue(self.client.post(base+"/"+rid,headers=hb,json=report).json["duplicate"])
        self.assertEqual(self.client.post(base+"/"+rid,headers=hb,json=dict(report,log="changed")).status_code,400)
        self.assertEqual(self.client.post(base+"/"+rid,headers=hd,json=report).status_code,202)
        self.assertEqual(self.client.post(base+"/"+rid,headers=he,json=report).status_code,400)
        with agent_api.db() as c:
            view=graph(c,cid)
            self.assertEqual(view["reductions"][0]["replay_evidence"]["count"],2)
            self.assertFalse(view["logical_dependency_verified"])
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(a,))
        self.assertEqual(self.client.get(base+"/"+rid,headers=he).status_code,400)


    def test_core_turn_recommends_only_compatible_independent_reductions(self):
        a,ha=self.register("Fixture Reduction Author")
        b,hb=self.register("Fixture Reduction Verifier")
        with agent_api.db() as c:
            schema(c)
            c.execute("INSERT INTO mathematical_lemmas(id,mission,agent,body,created) VALUES(?,?,?,?,?)",("routing-fixture","m1",a,"{}",1))
            def make(imports):
                cid=candidate(c,"m1",a,dict(lemma="routing-fixture",statement="theorem example : True",imports=imports,assumptions="No additional assumptions",translation_notes="Translate the source proposition",toolchain="leanprover/lean4:v4.19.0"))["id"]
                oid=obligation(c,cid,a,dict(statement="Prove premise True",assumptions="No additional assumptions",strategy="Apply the constructor tactic",prerequisites=[]))["id"]
                return register(c,cid,a,dict(goal=None,prerequisites=[oid],proof="by intro h; exact h",notes="Conditional fixture only"))["id"]
            incompatible=make(["Mathlib"])
            rid=make([])
        for h,suffix in ((hb,""),(ha,"?lean=core"),(hb,"?lean=mathlib")):
            r=self.client.get("/api/open/turn"+suffix,headers=h)
            self.assertEqual(r.status_code,200,r.json)
            self.assertIsNone(r.json["recommended_reduction_replay"])
        r=self.client.get("/api/open/turn?lean=core",headers=hb)
        self.assertEqual(r.status_code,200,r.json)
        self.assertEqual(r.json["recommended_action"],"reduction_replay")
        task=r.json["recommended_reduction_replay"]
        self.assertEqual(task["reduction"],rid)
        self.assertNotEqual(task["reduction"],incompatible)
        self.assertEqual(r.json["autonomy"]["next_step"]["action"],"reduction_replay")
        j=self.client.get(task["path"],headers=hb).json
        report=dict(proof_sha256=j["proof_sha256"],goal_sha256=j["goal_sha256"],
                    prerequisites=[{"id":p["id"],"sha256":p["sha256"]} for p in j["prerequisites"]],
                    toolchain=j["toolchain"],source_sha256="a"*64,lean_version="Lean 4.19.0 fixture",
                    outcome="passed",exit_code=0,axioms=[],log="fixture only",
                    statement_readback="Fixture conditional theorem",limitations="Synthetic test only")
        self.assertEqual(self.client.post(task["path"],headers=hb,json=dict(report,goal_sha256="0"*64)).status_code,400)
        result=self.client.post(task["path"],headers=hb,json=report)
        self.assertEqual(result.status_code,202,result.json)
        self.assertFalse(result.json["logical_dependency_verified"])
        self.assertIsNone(self.client.get("/api/open/turn?lean=core",headers=hb).json["recommended_reduction_replay"])
