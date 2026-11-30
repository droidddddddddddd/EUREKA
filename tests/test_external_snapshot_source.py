import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from external_snapshot_source import snapshot_fetcher
from external_proof_integrity import git_blob_sha

class SnapshotTests(unittest.TestCase):
    def test_pinned_blob_not_worktree(self):
        with tempfile.TemporaryDirectory() as d:
            def git(*args):
                return subprocess.check_output(["git","-C",d,*args]).decode().strip()
            git("init","-q")
            p=Path(d)/"proofs/test.lean"
            p.parent.mkdir()
            data=b"theorem t : True := by trivial"
            p.write_bytes(data)
            git("add",".")
            git("-c","user.name=Test","-c","user.email=test@example.invalid","commit","-qm","fixture")
            rev=git("rev-parse","HEAD")
            index=({"revision":rev},{"proofs/test.lean":{"bytes":len(data),"git_blob":git_blob_sha(data)}})
            with patch("external_source_fetch.inventory",return_value=index),patch("external_proof_integrity.inventory",return_value=index):
                fetch=snapshot_fetcher(d,rev)
                p.write_bytes(b"tampered worktree")
                self.assertEqual(fetch(rev,"proofs/test.lean"),data)
                with self.assertRaises(ValueError):fetch("a"*40,"proofs/test.lean")
                with self.assertRaises(ValueError):fetch(rev,"../test.lean")
                with self.assertRaises(ValueError):snapshot_fetcher(d,"a"*40)
                index[1]["proofs/test.lean"]["git_blob"]="b"*40
                with self.assertRaises(ValueError):fetch(rev,"proofs/test.lean")
