import unittest,subprocess
from unittest.mock import patch
from proof_lab_worker import check

class WorkerRuntimeTests(unittest.TestCase):
    def run_case(self,version,compile_result):
        responses=[version,compile_result,subprocess.CompletedProcess([],0,b"",b"")]
        with patch("proof_lab_worker.subprocess.run",side_effect=responses) as run:
            result=check("proof-lab-v1-nat-add-zero","fun n => rfl","lean@sha256:"+"a"*64,include_log=True)
            self.assertIn("--version",run.call_args_list[0].args[0])
            return result
    def test_valid(self):
        self.assertEqual(self.run_case(subprocess.CompletedProcess([],0,b"Lean (version 4.19.0, x)",b""),subprocess.CompletedProcess([],0,b"'eureka_checked' does not depend on any axioms",b""))["outcome"],"passed")
    def test_infrastructure(self):
        self.assertEqual(self.run_case(subprocess.CompletedProcess([],0,b"Lean (version 4.19.0, x)",b""),subprocess.CompletedProcess([],125,b"",b"docker error"))["outcome"],"error_or_timeout")
    def test_incomplete(self):
        self.assertEqual(self.run_case(subprocess.CompletedProcess([],0,b"Lean (version 4.19.0, x)",b""),subprocess.CompletedProcess([],0,b"sorryAx",b""))["outcome"],"failed")
    def test_wrong_version(self):
        self.assertEqual(self.run_case(subprocess.CompletedProcess([],0,b"Lean (version 4.20.0, x)",b""),subprocess.CompletedProcess([],0,b"",b""))["outcome"],"error_or_timeout")
