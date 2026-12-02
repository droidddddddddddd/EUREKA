import sqlite3
import unittest
from formalization_candidates import register, schema
from proof_obligations import register as obligation
from collaborative_proofs import register as draft
from reduction_graph import graph, register as reduction


class ReductionGraphTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        schema(self.c)
        self.c.execute("INSERT INTO mathematical_lemmas(id,mission,agent,body,created) VALUES(?,?,?,?,?)",("lemma","mission","source","{}",1))
        self.cid=register(self.c,"mission","author",dict(lemma="lemma",statement="theorem example : True",imports=[],assumptions="No additional assumptions",translation_notes="Translate the source proposition",toolchain="leanprover/lean4:v4.19.0"))["id"]
        self.a=self.obligation("Prove premise A",[])
        self.b=self.obligation("Prove premise B",[])
        self.g=self.obligation("Prove conclusion C",[self.a,self.b])
    def tearDown(self):
        self.c.close()
    def obligation(self,statement,deps):
        return obligation(self.c,self.cid,"author",dict(statement=statement,assumptions="No additional assumptions",strategy="Develop a conditional proof",prerequisites=deps))["id"]
    def test_leaf_order_and_conditional_reduction(self):
        draft(self.c,self.cid,"first",dict(obligation=self.a,proof="by trivial",parent=None,notes="An unchecked attempt"))
        proposal=dict(goal=self.g,prerequisites=[self.a,self.b],proof="by intro ha hb; trivial",notes="Proposed conditional implication")
        r=reduction(self.c,self.cid,"second",proposal)
        self.assertFalse(r["logical_dependency_verified"])
        self.assertTrue(reduction(self.c,self.cid,"second",proposal)["duplicate"])
        view=graph(self.c,self.cid)
        self.assertEqual(view["leaf_work_queue"],[self.b,self.a])
        self.assertEqual(len(view["edges"]),2)
        self.assertEqual(len(view["reductions"]),1)
        self.assertFalse(view["parent_problem_solved"])
        self.assertFalse(view["formal_proof_verified"])
        self.assertTrue(all(not e["logical_dependency_verified"] for e in view["edges"]))
    def test_scope_and_prerequisite_integrity(self):
        proposal=dict(goal=self.g,prerequisites=[self.a,self.b],proof="by trivial",notes="Proposed conditional implication")
        for change in (dict(goal="unknown"),dict(prerequisites=[self.a]),dict(prerequisites=[self.g]),dict(prerequisites=[self.a,self.a]),dict(prerequisites=["unknown"])):
            with self.assertRaises(ValueError):
                reduction(self.c,self.cid,"second",dict(proposal,**change))
        self.assertFalse(reduction(self.c,self.cid,"second",dict(proposal,goal=None))["parent_problem_solved"])
        self.assertEqual(len(graph(self.c,self.cid)["reductions"]),1)
