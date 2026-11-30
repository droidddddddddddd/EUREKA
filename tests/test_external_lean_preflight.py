import unittest
from external_lean_preflight import assess

class ExternalLeanPreflightTests(unittest.TestCase):
    def test_eligibility_is_not_certification(self):
        receipt={"integrity_verified":True,"sha256":"a"*64,"possible_unproven_assumptions":[]}
        target={"statement_fidelity_verified":True,"statement_sha256":"b"*64,"source_sha256":"a"*64}
        image="lean@sha256:"+"c"*64
        result=assess(receipt,target,image)
        self.assertEqual(result["status"],"eligible_for_operator_review")
        self.assertFalse(result["formal_proof_verified"])
        self.assertEqual(result["championship_points"],0)
        for bad_receipt,bad_target,bad_image in [
            ({**receipt,"integrity_verified":False},target,image),
            ({**receipt,"possible_unproven_assumptions":["sorry"]},target,image),
            (receipt,{**target,"source_sha256":"d"*64},image),
            (receipt,target,"lean:latest"),
            (receipt,None,image),
        ]:
            self.assertEqual(assess(bad_receipt,bad_target,bad_image)["status"],"blocked")
