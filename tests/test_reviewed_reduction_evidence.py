import copy
import json
import unittest
from reviewed_reduction_evidence import evidence, for_mission, SOURCE, RECEIPT, PREMISE, CONCLUSION, ERDOS_396


class ReviewedReductionEvidenceTests(unittest.TestCase):
    def test_real_receipt_and_conditional_scope(self):
        d=evidence()
        self.assertEqual(d["status"],"kernel_checked_conditional_reduction")
        self.assertTrue(d["implication_kernel_checked"])
        self.assertEqual(d["premise"]["mission"],PREMISE)
        self.assertEqual(d["conclusion"]["mission"],CONCLUSION)
        self.assertFalse(d["premise_established_by_this_receipt"])
        self.assertFalse(d["parent_problem_solved"])
        self.assertFalse(d["formal_proof_verified"])
        self.assertFalse(d["novelty_verified"])
        self.assertEqual(d["axioms"],[])
        self.assertTrue(d["network_isolated"])
        self.assertIsNone(for_mission("unrelated"))
        for mid in (PREMISE,CONCLUSION,ERDOS_396):
            self.assertTrue(for_mission(mid)["implication_kernel_checked"])
    def test_tamper_fails_closed(self):
        source=SOURCE.read_bytes()
        archive=json.loads(RECEIPT.read_text(encoding="utf-8"))
        self.assertFalse(evidence(source+b"\n",archive)["implication_kernel_checked"])
        for key,value in (("network_isolated",False),("log_sha256","0"*64),("file_sha256","0"*64),("outcome","failed"),("theorems",[])):
            altered=copy.deepcopy(archive)
            altered["receipt"][key]=value
            self.assertFalse(evidence(source,altered)["implication_kernel_checked"])
