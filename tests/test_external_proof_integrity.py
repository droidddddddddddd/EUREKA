import unittest
from unittest.mock import patch
from external_proof_integrity import inspect, git_blob_sha

class ExternalProofIntegrityTests(unittest.TestCase):
    def test_integrity_and_tampering(self):
        path = "proofs/example.lean"
        data = b"theorem example : True := by trivial\n"
        snapshot = {"revision": "a" * 40}
        rows = {path: {"bytes": len(data), "git_blob": git_blob_sha(data)}}
        with patch("external_proof_integrity.inventory", return_value=(snapshot, rows)):
            result = inspect(path, data)
            self.assertTrue(result["integrity_verified"])
            self.assertFalse(result["formal_proof_verified"])
            self.assertFalse(result["prize_eligibility_verified"])
            self.assertEqual(result["championship_points"], 0)
            with self.assertRaises(ValueError):
                inspect(path, data.replace(b"True", b"true"))
            with self.assertRaises(ValueError):
                inspect("proofs/unknown.lean", data)

    def test_assumption_warning(self):
        path = "proofs/example.lean"
        data = b"theorem example : True := by sorry"
        with patch("external_proof_integrity.inventory", return_value=({"revision": "a"*40}, {path: {"bytes": len(data), "git_blob": git_blob_sha(data)}})):
            self.assertTrue(inspect(path, data)["possible_unproven_assumptions"])
