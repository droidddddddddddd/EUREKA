import unittest
from pathlib import Path
from unittest.mock import patch
from tools import research_lean_container as r

class ResearchContainerTests(unittest.TestCase):
    def test_container_policy(self):
        args=r.container_args("test",Path("/verified-lean"),Path("/input.lean"),["/lean/bin/lean","/proof.lean"])
        for flag in ("--network=none","--read-only","--cap-drop=ALL","--security-opt=no-new-privileges","--user=65534:65534","--pids-limit=64","--memory=768m","--memory-swap=768m","--cpus=1","--pull=never","--log-driver=none","--ipc=none"):
            self.assertIn(flag,args)
        self.assertEqual(args.count("--mount"),2)
        self.assertIn("type=bind,source=/verified-lean,target=/lean,readonly",args)
        self.assertIn("type=bind,source=/input.lean,target=/proof.lean,readonly",args)
        self.assertNotIn("--privileged",args)
        self.assertTrue(r.IMAGE.startswith("amd64/ubuntu@sha256:"))
        self.assertEqual(args[-2:],[r.IMAGE,"/proof.lean"])

    def test_policy_fail_closed_and_output_scope(self):
        with patch.object(r,"run_bounded") as run:
            self.assertEqual(r.checked(Path("/lean"),"theorem t : False := by sorry")["outcome"],"rejected")
            self.assertEqual(r.checked(Path("/lean"),"import Mathlib\ntheorem t : True := by trivial")["outcome"],"rejected")
            run.assert_not_called()
        with patch.object(r,"run_bounded",return_value=("completed",0,"'t' does not depend on any axioms\n")):
            out=r.checked(Path("/lean"),"theorem t : True := by trivial\n")
            self.assertEqual(out["outcome"],"passed")
            self.assertFalse(out["formal_proof_verified"])
            self.assertFalse(out["parent_problem_solved"])
        with patch.object(r,"run_bounded",return_value=("completed",0,"no declaration evidence")):
            self.assertEqual(r.checked(Path("/lean"),"theorem t : True := by trivial")["outcome"],"failed")
        for state,rc in (("timeout",None),("output_limit",None),("completed",125),("completed",137)):
            with patch.object(r,"run_bounded",return_value=(state,rc,"")):
                self.assertEqual(r.checked(Path("/lean"),"theorem t : True := by trivial")["outcome"],"infrastructure_or_resource_limit")
