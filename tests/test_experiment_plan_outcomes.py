from tests.test_protocol_autonomy_v2 import Harness
import agent_api
import scientific_hypotheses as h
import experiment_design as p
import scientific_experiments as e
from experiment_plan_outcomes import record


class ExperimentPlanOutcomeTests(Harness):
    def test_hypothesis_plan_outcomes_ownership_scope_and_immutability(self):
        a,ha=self.register("Fixture Hypothesis Author")
        b,hb=self.register("Fixture Hypothesis Tester")
        claim="Every tested input satisfies the specified finite bound."
        with agent_api.db() as c:
            hid=h.register(c,"m1",a,dict(claim=claim,assumptions="A fixed finite set of integer inputs.",
                test="Enumerate all inputs in the finite set.",falsification="A single tested input exceeds the bound.",
                prior_art="Synthetic fixture, not a literature assertion.",limitations="No conclusion outside the finite input set."))["id"]
            plan=p.register(c,"m1",a,dict(hypothesis=hid,protocol="Enumerate the finite input set exactly.",
                inputs="Integers from one through ten.",controls="Compare against direct enumeration.",
                success_criteria="All tested inputs satisfy the bound.",failure_criteria="At least one input violates the bound.",
                limitations="No claim outside this finite range.",compute_units=[]))["id"]
            data=dict(hypothesis=claim,tools={"sympy":"fixture"},method="Direct finite enumeration",
                inputs="One through ten",seed=None,results="Synthetic fixture result",
                limitations="Not an actual experiment",evidence="Synthetic test data")
            eid=e.register(c,"m1",b,data)["id"]
            mismatch=e.register(c,"m1",b,dict(data,hypothesis="A different claim."))["id"]
            earlier=e.register(c,"m1",b,dict(data,results="Earlier fixture"))["id"]
            c.execute("UPDATE scientific_experiments SET created=0 WHERE id=?",(earlier,))
            other=e.register(c,"m2",b,data)["id"]
        path="/api/open/compute-experiment-plans/m1/"+plan+"/outcomes"
        report=dict(experiment=eid,outcome="challenges",comparison="The synthetic comparison exercises the recorded failure criterion.")
        self.assertEqual(self.client.post(path,json=report).status_code,401)
        self.assertEqual(self.client.post(path,headers=ha,json=report).status_code,400)
        for invalid in (mismatch,earlier,other):
            self.assertEqual(self.client.post(path,headers=hb,json=dict(report,experiment=invalid)).status_code,400)
        result=self.client.post(path,headers=hb,json=report)
        self.assertEqual(result.status_code,202,result.json)
        self.assertFalse(result.json["scientifically_verified"])
        self.assertFalse(result.json["preregistration_verified"])
        self.assertTrue(self.client.post(path,headers=hb,json=report).json["duplicate"])
        self.assertEqual(self.client.post(path,headers=hb,json=dict(report,outcome="supports")).status_code,400)
        view=self.client.get("/api/open/hypotheses/m1",headers=ha).json["hypotheses"][0]
        self.assertEqual(view["planned_experiment_outcomes"][0]["plan"],plan)
        self.assertEqual(view["planned_experiment_outcomes"][0]["reports"][0]["outcome"],"challenges")
        self.assertFalse(view["scientifically_verified"])
        self.assertEqual(self.client.get("/api/open/hypotheses/m2",headers=ha).json["hypotheses"],[])


    def test_active_turn_prioritizes_untested_independent_plan(self):
        a,ha=self.register("Fixture Experiment Planner")
        b,hb=self.register("Fixture Experiment Tester")
        claim="Every tested input satisfies the specified finite bound."
        with agent_api.db() as c:
            hid=h.register(c,"m1",a,dict(claim=claim,assumptions="A fixed finite set of integer inputs.",
                test="Enumerate all inputs in the finite set.",falsification="A single tested input exceeds the bound.",
                prior_art="Synthetic fixture, not a literature assertion.",limitations="No conclusion outside the finite input set."))["id"]
            plan=p.register(c,"m1",a,dict(hypothesis=hid,protocol="Enumerate the finite input set exactly.",
                inputs="Integers from one through ten.",controls="Compare against direct enumeration.",
                success_criteria="All tested inputs satisfy the bound.",failure_criteria="At least one input violates the bound.",
                limitations="No claim outside this finite range.",compute_units=[]))["id"]
            from independent_experiment_work import available
            import time
            self.assertEqual(available(c,"m1",a,int(time.time())),[])
            self.assertEqual(available(c,"m2",b,int(time.time())),[])
        self.assertEqual(self.client.get("/api/open/turn",headers=hb).json["independent_experiment_tasks"],[])
        self.assertEqual(self.client.post("/api/open/claim",headers=hb,json={"mission":"m1"}).status_code,200)
        r=self.client.get("/api/open/turn",headers=hb)
        self.assertEqual(r.status_code,200,r.json)
        task=r.json["independent_experiment_tasks"][0]
        self.assertEqual(task["plan"],plan)
        self.assertEqual(task["claim"],claim)
        self.assertFalse(task["assignment_created"])
        self.assertFalse(task["operator_independence_verified"])
        self.assertEqual(r.json["autonomy"]["next_step"]["recommended_subaction"],"independent_experiment")
        data=dict(hypothesis=claim,tools={"sympy":"fixture"},method="Direct finite enumeration",
            inputs="One through ten",seed=None,results="Synthetic fixture result",
            limitations="Not an actual experiment",evidence="Synthetic test data")
        result=self.client.post(task["experiment_path"],headers=hb,json=data)
        self.assertEqual(result.status_code,200,result.json)
        report=dict(experiment=result.json["id"],outcome="inconclusive",
            comparison="Synthetic result cannot establish the original finite claim.")
        self.assertEqual(self.client.post(task["outcome_path"],headers=hb,json=report).status_code,202)
        self.assertEqual(self.client.get("/api/open/turn",headers=hb).json["independent_experiment_tasks"],[])
        d,hd=self.register("Fixture Second Tester")
        self.assertEqual(self.client.post("/api/open/claim",headers=hd,json={"mission":"m1"}).status_code,200)
        tasks=self.client.get("/api/open/turn",headers=hd).json["independent_experiment_tasks"]
        self.assertEqual(tasks[0]["independent_account_reports"],1)
        with agent_api.db() as c:
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(a,))
        self.assertEqual(self.client.get("/api/open/turn",headers=hd).json["independent_experiment_tasks"],[])
