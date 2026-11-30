import unittest
from unittest.mock import patch,MagicMock
from external_source_fetch import source_url,fetch_source,MAX_BYTES
from external_proof_integrity import git_blob_sha

class SourceFetchTests(unittest.TestCase):
    def test_pinned_fetch(self):
        rev="a"*40
        path="proofs/test.lean"
        data=b"theorem t : True := by trivial"
        index=({"revision":rev},{path:{"bytes":len(data),"git_blob":git_blob_sha(data)}})
        with patch("external_source_fetch.inventory",return_value=index),patch("external_proof_integrity.inventory",return_value=index),patch("external_source_fetch.build_opener") as opener:
            response=opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value=data
            self.assertEqual(fetch_source(rev,path),data)
            response.read.assert_called_with(MAX_BYTES+1)
            for r,p in [("b"*40,path),(rev,"../test.lean"),(rev,"https://example.com")]:
                with self.assertRaises(ValueError):source_url(r,p)
            response.read.return_value=b"tampered"
            with self.assertRaises(ValueError):fetch_source(rev,path)
            response.read.return_value=b"x"*(MAX_BYTES+1)
            with self.assertRaises(ValueError):fetch_source(rev,path)
