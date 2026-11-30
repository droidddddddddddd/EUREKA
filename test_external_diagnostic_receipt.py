import copy
import unittest
from external_diagnostic_receipt import pilot_receipt, build_receipt

class DiagnosticReceiptTests(unittest.TestCase):
    def test_stable_and_noncertifying(self):
        a=pilot_receipt()
        self.assertEqual(a,pilot_receipt())
        self.assertEqual(len(a["receipt_sha256"]),64)
        self.assertFalse(a["authenticated"])
        self.assertFalse(a["body"]["formal_proof_verified"])
        self.assertFalse(a["body"]["parent_problem_solved"])
        self.assertEqual(a["body"]["championship_points"],0)

    def test_inconsistent_records_rejected(self):
        body=pilot_receipt()["body"]
        for record,key,value in (
            ("verdict","target","other"),
            ("verdict","prerequisite","reductions/other.lean"),
            ("pinned_pilot","revision","wrong"),
            ("pinned_pilot","allowed_axioms",["sorryAx"]),
            ("execution","workflow_conclusion","failure"),
        ):
            with self.subTest(record=record,key=key):
                b=copy.deepcopy(body)
                b[record][key]=value
                with self.assertRaises(ValueError):
                    build_receipt(b["execution"],b["verdict"],b["pinned_pilot"])
