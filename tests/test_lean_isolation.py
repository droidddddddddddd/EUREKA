import unittest
from unittest.mock import patch
from tools import lean_pr_check as checker

class IsolationTests(unittest.TestCase):
    @patch.object(checker.shutil, "which", return_value=None)
    @patch.object(checker.subprocess, "run")
    def test_no_unshare_no_execution(self, run, which):
        rc, log, isolated, timeout = checker.compile_file("/fake/lean", "theorem t : True := trivial", ["t"])
        run.assert_not_called()
        self.assertIsNone(rc)
        self.assertFalse(isolated)
        self.assertFalse(timeout)
        self.assertIn("refused", log)
