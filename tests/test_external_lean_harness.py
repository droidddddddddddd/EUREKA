import unittest
from unittest.mock import patch
from types import SimpleNamespace
from external_lean_harness import compile_candidate

class HarnessTests(unittest.TestCase):
    def test_isolation_and_noncertification(self):
        data=b"theorem example : True := by trivial"
        import hashlib
        digest=hashlib.sha256(data).hexdigest()
        receipt={"integrity_verified":True,"sha256":digest,"possible_unproven_assumptions":[]}
        target={"statement_fidelity_verified":True,"statement_sha256":"b"*64,"source_sha256":digest}
        image="lean@sha256:"+"c"*64
        with patch("external_lean_harness.inspect",return_value=receipt), patch("external_lean_harness.capture",return_value={"exit_code":0,"output":"fixture"}) as run:
            result=compile_candidate("proofs/example.lean",data,target,image)
            cmd=run.call_args.args[0]
            for flag in ("--network=none","--read-only","--pull=never","--cap-drop=ALL","--user=65534:65534"):
                self.assertIn(flag,cmd)
            self.assertEqual(run.call_args.kwargs["timeout"],60)
            self.assertEqual(result["status"],"compiled_candidate")
            self.assertFalse(result["formal_proof_verified"])
            self.assertTrue(result["axiom_audit_required"])
            self.assertEqual(result["compiler_evidence"]["output"],"fixture")
            run.reset_mock()
            self.assertEqual(compile_candidate("proofs/example.lean",data,target,"lean:latest")["status"],"blocked")
            run.assert_not_called()
