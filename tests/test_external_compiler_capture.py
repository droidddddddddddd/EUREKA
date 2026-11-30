import sys
import subprocess
import unittest
from external_compiler_capture import capture
from external_compiler_evidence import MAX_LOG_BYTES

class CaptureTests(unittest.TestCase):
    def test_real_output(self):
        result=capture([sys.executable,"-c","import sys; print('fixture'); print('diagnostic',file=sys.stderr); sys.exit(2)"])
        self.assertEqual(result["exit_code"],2)
        self.assertIn("fixture",result["output"])
        self.assertIn("diagnostic",result["output"])
    def test_output_bound(self):
        result=capture([sys.executable,"-c","print('x'*200000)"])
        self.assertTrue(result["output_truncated"])
        self.assertEqual(len(result["output"]),MAX_LOG_BYTES)
    def test_timeout(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            capture([sys.executable,"-c","import time; time.sleep(10)"],timeout=0.1)
