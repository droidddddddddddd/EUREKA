import sqlite3
import unittest
from formalization_candidates import register, schema
from proof_obligations import register as obligation
from collaborative_proofs import register as draft
from formalization_reviews import record, summary
from formalization_verification import assess

class FormalizationTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        schema(self.c)
        self.c.execute("INSERT INTO mathematical_lemmas(id,mission,agent,body,created) VALUES(?,?,?,?,?)",("lemma","mission","source","{}",1))
        self.data=dict(lemma="lemma",statement="theorem example : True",imports=[],assumptions="No additional assumptions",translation_notes="Translate the source proposition",toolchain="leanprover/lean4:v4.19.0")
        self.cid=register(self.c,"mission","author",self.data)["id"]
    def tearDown(self):
        self.c.close()
    def test_duplicate_and_scope(self):
        self.assertTrue(register(self.c,"mission","author",self.data)["duplicate"])
        with self.assertRaises(ValueError):register(self.c,"other","author",self.data)
    def test_reviews(self):
        review={k:"Detailed mathematical comparison of the source." for k in ("assumptions","quantifiers","domains","comparison","limitations")}
        review["outcome"]="supports"
        for author in ("source","author"):
            with self.assertRaises(ValueError):record(self.c,self.cid,author,review)
        record(self.c,self.cid,"reviewer",review)
        self.assertFalse(summary(self.c,self.cid)["statement_equivalence_verified"])
        record(self.c,self.cid,"critic",dict(review,outcome="challenges"))
        self.assertEqual(summary(self.c,self.cid)["state"],"challenged")
    def test_draft_lineage(self):
        o=obligation(self.c,self.cid,"author",dict(statement="Prove the proposition True",assumptions="No additional assumptions",strategy="Apply the constructor tactic",prerequisites=[]))["id"]
        body=dict(obligation=o,proof="by trivial",parent=None,notes="First proof attempt")
        d=draft(self.c,self.cid,"author",body)["id"]
        self.assertTrue(draft(self.c,self.cid,"author",body)["duplicate"])
        child=draft(self.c,self.cid,"collaborator",dict(body,parent=d,proof="by constructor"))
        self.assertFalse(child["formal_proof_verified"])
        with self.assertRaises(ValueError):draft(self.c,self.cid,"collaborator",dict(body,parent=d,obligation=None))
        self.assertEqual(assess(self.c,self.cid,d)["state"],"awaiting_evidence")
