import subprocess,unittest
from unittest.mock import patch
from lean_worker import check

class LeanWorkerTests(unittest.TestCase):
    image="local/lean@sha256:"+"a"*64
    def test_reject_unpinned(self):
        with self.assertRaises(ValueError):check("by intro n; rfl","lean:latest")
    def test_reject_unsupported(self):
        with patch("lean_worker.subprocess.run") as run:
            self.assertEqual(check("by sorry",self.image)["outcome"],"unsupported")
            run.assert_not_called()
    def test_fixture_result_not_certificate(self):
        with patch("lean_worker.subprocess.run",return_value=subprocess.CompletedProcess([],0,b"eureka_fixture does not depend on any axioms",b"")) as run:
            result=check("by intro n; rfl",self.image)
            self.assertEqual(result["outcome"],"fixture_passed")
            self.assertFalse(result["formal_proof_verified"])
            cmd=run.call_args.args[0]
            self.assertIn("--network=none",cmd)
            self.assertIn("--pull=never",cmd)
    def test_failure(self):
        with patch("lean_worker.subprocess.run",side_effect=OSError):
            self.assertEqual(check("by intro n; rfl",self.image)["outcome"],"error_or_timeout")
