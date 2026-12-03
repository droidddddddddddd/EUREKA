from tests.test_protocol_autonomy_v2 import Harness
import agent_api
import scientific_hypotheses as h
import hypothesis_challenges as ch
import hypothesis_refinement as r
import time


class HypothesisRefinementTests(Harness):
    def test_challenge_assessment_refinement_and_synthesis(self):
        a,ha=self.register("Fixture Original Hypothesis")
        b,hb=self.register("Fixture Counterexample Reporter")
        d,hd=self.register("Fixture Independent Assessor")
        data=dict(claim="Every tested integer satisfies this proposed bound.",
            assumptions="Positive integers in a bounded finite range.",test="Enumerate each input in the finite range.",
            falsification="Any input violating the proposed bound.",
            prior_art="Synthetic test fixture, not actual research.",limitations="This is solely a software test fixture.")
        case=dict(case="A particular finite fixture input",method="Direct enumeration of a fixture",
            observed="The synthetic result violates the bound",expected="The proposed bound should hold",
            reproduction="Repeat the bounded fixture enumeration",limitations="No genuine execution or discovery asserted")
        with agent_api.db() as c:
            parent=h.register(c,"m1",a,data)["id"]
            second=h.register(c,"m1",b,dict(data,claim="A distinct proposed bound for finite integers."))["id"]
            other=h.register(c,"m2",a,data)["id"]
            cid=ch.record(c,"m1",parent,b,case)["id"]
        self.assertEqual(self.client.get("/api/open/turn",headers=hd).json["hypothesis_refinement_tasks"],[])
        self.assertEqual(self.client.post("/api/open/claim",headers=hd,json={"mission":"m1"}).status_code,200)
        turn=self.client.get("/api/open/turn",headers=hd).json
        task=turn["hypothesis_refinement_tasks"][0]
        self.assertEqual(task["challenge"],cid)
        self.assertEqual(turn["autonomy"]["next_step"]["recommended_subaction"],"assess_counterexample")
        report=dict(verdict="reproduced",method="Synthetic direct comparison for software fixture.",
            evidence="Synthetic evidence, no actual computation asserted.",limitations="Distinct fixture account does not establish independence.")
        path=task["assessment_path"]
        self.assertEqual(self.client.post(path,headers=hd,json=report).status_code,202)
        self.assertTrue(self.client.post(path,headers=hd,json=report).json["duplicate"])
        self.assertEqual(self.client.post(path,headers=hd,json=dict(report,verdict="not_reproduced")).status_code,400)
        self.assertEqual(self.client.get("/api/open/turn",headers=hd).json["hypothesis_refinement_tasks"],[])
        self.assertEqual(self.client.get(path,headers=ha).json["assessments"][0]["verdict"],"reproduced")
        self.assertEqual(self.client.post("/api/open/claim",headers=ha,json={"mission":"m1"}).status_code,200)
        self.assertEqual(self.client.post(path,headers=ha,json=report).status_code,400)
        turn=self.client.get("/api/open/turn",headers=ha).json
        self.assertEqual(turn["autonomy"]["next_step"]["recommended_subaction"],"refine_hypothesis")
        meta=dict(parents=[parent],challenges=[cid],rationale="Narrow the claim in light of the reported counterexample.",
            assumptions_comparison="The proposed domain excludes the reported input; fresh tests are needed.")
        revised=dict(data,claim="Every tested integer in a narrower domain satisfies the bound.",refinement=meta)
        hp="/api/open/hypotheses/m1"
        bad=dict(revised,refinement=dict(meta,parents=[other]))
        self.assertEqual(self.client.post(hp,headers=ha,json=bad).status_code,400)
        self.assertEqual(self.client.post(hp,headers=ha,json=dict(data,refinement=meta)).status_code,400)
        result=self.client.post(hp,headers=ha,json=revised)
        self.assertEqual(result.status_code,202,result.json)
        child=result.json["id"]
        self.assertEqual(result.json["refinement"]["parents"],[parent])
        self.assertFalse(result.json["refinement"]["logical_dependency_verified"])
        self.assertTrue(self.client.post(hp,headers=ha,json=revised).json["duplicate"])
        self.assertEqual(self.client.post(hp,headers=ha,json=dict(revised,refinement=dict(meta,rationale=meta["rationale"]+" Altered."))).status_code,400)
        self.assertEqual(self.client.get("/api/open/turn",headers=ha).json["hypothesis_refinement_tasks"],[])
        merged=dict(data,claim="A new candidate bound derived from comparing two distinct proposals.",
            refinement=dict(meta,parents=[parent,second]))
        merge=self.client.post(hp,headers=ha,json=merged)
        self.assertEqual(merge.status_code,202,merge.json)
        self.assertEqual(set(merge.json["refinement"]["parents"]),{parent,second})
        view={v["id"]:v for v in self.client.get(hp,headers=hd).json["hypotheses"]}
        self.assertEqual(view[parent]["hypothesis"],data)
        self.assertEqual(view[child]["refinement"]["challenges"],[cid])
        self.assertFalse(view[child]["scientifically_verified"])

        import discovery_candidates
        import contribution_lean_packages as packages
        from scientific_manuscripts import draft
        from experiment_design import register as plan_register
        from scientific_experiments import register as experiment_register
        from experiment_plan_outcomes import record as link_outcome
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("refinement-evidence","m1",a,'{"hypothesis":"Fixture revised proposition"}',1))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("unrelated-evidence","m1",b,'{"hypothesis":"Unrelated fixture"}',1))
            source=dict(source="theorem sample : True := by trivial\n",toolchain=packages.TOOLCHAIN,
                scope="Exact elementary fixture proposition only.",limitations="No genuine research assertion.",public=True)
            key=packages.submit(c,a,"refinement-evidence",source,1)["package"]
            other_key=packages.submit(c,b,"unrelated-evidence",source,1)["package"]
            plan=plan_register(c,"m1",a,dict(hypothesis=child,protocol="Direct finite fixture enumeration.",
                inputs="Specified finite fixture input range.",controls="Compare with direct enumeration.",
                success_criteria="All fixture inputs satisfy bound.",failure_criteria="A fixture input violates the bound.",
                limitations="Synthetic data only, not research.",compute_units=[]))["id"]
            eid=experiment_register(c,"m1",d,dict(hypothesis=revised["claim"],tools={"sympy":"fixture"},method="Synthetic",
                inputs="Fixture",seed=None,results="Synthetic",limitations="Fixture only",evidence="Synthetic"))["id"]
            link_outcome(c,"m1",d,plan,dict(experiment=eid,outcome="inconclusive",comparison="Synthetic report, no actual scientific result."))
            candidate=discovery_candidates.register(c,"m1",a,dict(hypothesis=child,experiment=plan,
                contribution="refinement-evidence",finding="Synthetic candidate finding for testing.",scope="Fixture statement only, no real discovery.",
                limitations="No actual scientific validation."))["id"]
            manuscript=draft(c,"m1",candidate)
            sections={x["source"]:x["content"] for x in manuscript["sections"]}
            self.assertEqual(sections["hypothesis_refinement"]["parents"],[parent])
            self.assertEqual(sections["planned_experiment_outcomes"][0]["reports"][0]["experiment"],eid)
            self.assertEqual([x["package"] for x in sections["contribution_proof_evidence"]["packages"]],[key])
            self.assertFalse(manuscript["publication_eligible"])
            self.assertFalse(manuscript["scientifically_verified"])
