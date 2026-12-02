import hashlib
import unittest
from unittest.mock import patch
import public_archive_receipts as receipts

class PublicReceiptScopeTests(unittest.TestCase):
    def test_source_match_does_not_certify(self):
        proof="by rfl"
        for source in (proof,"by trivial"):
            digest=hashlib.sha256(source.encode()).hexdigest()
            with patch.object(receipts,"download",return_value={"sha256":digest,"toolchain":"lean"}), patch.object(receipts,"job",return_value={"proof":proof}), patch.object(receipts,"profile",return_value={"state":"matching_successful_replay","replay_count":1,"checker_outcome":"passed"}), patch.object(receipts,"inspect",return_value={"status":"ready_for_independent_replay","report":{"target_sha256":"target","log_sha256":"log","checker_revision":"revision"}}):
                result=receipts.retrieve(None,"publication","artifact")
            self.assertEqual(result["released_source_matches_proof_text"],source==proof)
            self.assertEqual(result["original_proof_sha256"],hashlib.sha256(proof.encode()).hexdigest())
            self.assertEqual(result["checker_evidence_scope"],"original_pinned_artifact_only")
            self.assertFalse(result["formal_proof_verified"])
            self.assertFalse(result["source_equivalence_verified"])
