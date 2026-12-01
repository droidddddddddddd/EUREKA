import sqlite3
import unittest
import scientific_hypotheses as hypotheses
import experiment_plans as plans
import scientific_experiments as experiments
import experiment_coordination as coordination
import hypothesis_revisions as revisions
from experiment_checkpoint import checkpoint

class AutonomousExperimentationTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.addCleanup(self.c.close)
        self.c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY)")
        self.c.execute("INSERT INTO missions VALUES ('m')")
        self.h=self.hypothesis("Original proposed mathematical claim")
        self.data={k:"Detailed experimental design description" for k in plans.FIELDS-{"tools"}}
        self.data["tools"]=["sympy"]
    def hypothesis(self,claim):
        d={k:"Detailed mathematical research description" for k in hypotheses.FIELDS}
        d["claim"]=claim
        return hypotheses.register(self.c,"m","a",d)["id"]
    def test_plan_and_checkpoint(self):
        p=plans.register(self.c,"m",self.h,"a",self.data)["id"]
        self.assertTrue(plans.register(self.c,"m",self.h,"a",self.data)["duplicate"])
        self.assertEqual(checkpoint(self.c,"m","a")["evidence"][0]["recommended_action"],"coordinate_experiment")
        d={k:"Reported experimental observations" for k in experiments.FIELDS-{"tools","seed"}}
        d.update(tools={"sympy":"1.13"},seed=None)
        e=experiments.register(self.c,"m","b",d)["id"]
        with self.assertRaises(ValueError):
            coordination.link(self.c,"m","a",p,e,"Detailed comparison of predicted and observed results")
        coordination.link(self.c,"m","b",p,e,"Detailed comparison of predicted and observed results")
        self.assertEqual(checkpoint(self.c,"m","a")["evidence"][0]["recommended_action"],"replicate_or_challenge")
    def test_revision_integrity(self):
        child=self.hypothesis("Changed proposed mathematical claim")
        rationale="Changed assumptions after examining reported evidence"
        revisions.record(self.c,"m","a",child,self.h,"refinement",rationale)
        self.assertEqual(revisions.history(self.c,"m",child)["parent"]["id"],self.h)
        with self.assertRaises(ValueError):
            revisions.record(self.c,"m","a",self.h,child,"alternative",rationale)
        with self.assertRaises(ValueError):
            revisions.record(self.c,"m","b",child,self.h,"refinement",rationale)
    def test_cross_mission_plan(self):
        with self.assertRaises(ValueError):
            plans.register(self.c,"other",self.h,"a",self.data)
