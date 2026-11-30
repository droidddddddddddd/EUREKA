import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from external_proof_integrity import git_blob_sha
from external_verification_queue import enqueue, claim, complete

class ExternalQueueTests(unittest.TestCase):
    def test_persistent_lifecycle(self):
        path = "proofs/example.lean"
        data = b"theorem example : True := by trivial"
        index = ({"revision": "a"*40}, {path: {"bytes": len(data), "git_blob": git_blob_sha(data)}})
        with tempfile.TemporaryDirectory() as directory, patch("external_verification_queue.inventory", return_value=index), patch("external_proof_integrity.inventory", return_value=index):
            db = str(Path(directory)/"queue.db")
            with sqlite3.connect(db) as c:
                key = enqueue(c,path)
                self.assertEqual(enqueue(c,path),key)
                first = claim(c,key,now=100)
                self.assertIsNone(claim(c,key,now=101))
            with sqlite3.connect(db) as c:
                second = claim(c,key,now=400)
                self.assertEqual(second["attempt"],2)
                with self.assertRaises(ValueError):
                    complete(c,key,first["lease_token"],data,now=401)
                with self.assertRaises(ValueError):
                    complete(c,key,second["lease_token"],b"tampered",now=401)
                receipt = complete(c,key,second["lease_token"],data,now=402)
                self.assertTrue(receipt["integrity_verified"])
                self.assertFalse(receipt["formal_proof_verified"])
                self.assertIsNone(claim(c,key,now=1000))
                self.assertEqual(c.execute("SELECT COUNT(*) FROM external_verification_jobs").fetchone()[0],1)

    def test_retry_limit(self):
        with sqlite3.connect(":memory:") as c, patch("external_verification_queue.inventory",return_value=({"revision":"a"*40},{"proofs/x.lean":{"git_blob":"b"*40}})):
            key=enqueue(c,"proofs/x.lean")
            for now in (100,400,700):
                self.assertIsNotNone(claim(c,key,now=now))
            self.assertIsNone(claim(c,key,now=1000))
