import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from external_proof_integrity import git_blob_sha
from external_verification_queue import enqueue_batch, batch_status
from external_batch_worker import process_batch

class BatchTests(unittest.TestCase):
    def test_batch_worker(self):
        data=b"theorem example : True := by trivial"
        paths=["proofs/a.lean","proofs/b.lean"]
        index=({"revision":"a"*40},{p:{"bytes":len(data),"git_blob":git_blob_sha(data)} for p in paths})
        with tempfile.TemporaryDirectory() as d, patch("external_verification_queue.inventory",return_value=index), patch("external_proof_integrity.inventory",return_value=index):
            factory=lambda: sqlite3.connect(str(Path(d)/"jobs.db"))
            with factory() as c:
                with self.assertRaises(ValueError):
                    enqueue_batch(c,[paths[0],"unknown"])
                self.assertEqual(len(enqueue_batch(c,paths+[paths[0]])),2)
            results=process_batch(factory,lambda revision,path:data,limit=1)
            self.assertEqual(len(results),1)
            self.assertEqual(results[0]["status"],"integrity_checked")
            self.assertEqual(len(process_batch(factory,lambda revision,path:data)),1)
            self.assertEqual(process_batch(factory,lambda revision,path:data),[])
            with factory() as c:
                self.assertEqual(batch_status(c)["counts"],{"integrity_checked":2})
    def test_limits(self):
        for limit in (0,26,True):
            with self.assertRaises(ValueError):
                process_batch(None,None,limit)
