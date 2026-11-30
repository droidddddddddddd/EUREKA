import unittest
import sqlite3
import hashlib
import hmac
from copy import deepcopy
from external_replay_receipts import canonical
from external_replay_ledger import record, summary
from external_compiler_evidence import summarize_output

class LedgerTests(unittest.TestCase):
    def test_receipt_lifecycle(self):
        c=sqlite3.connect(":memory:")
        self.addCleanup(c.close)
        key=b"a"*32
        compiler=b"b"*32
        original={"source_sha256":"a"*64,"statement_sha256":"b"*64,"image":"fixture","exit_code":0,
                  "compiler_evidence":summarize_output(b"'fixture' does not depend on any axioms",0)}
        digest=hashlib.sha256(canonical(original)).hexdigest()
        payload={"reviewer":"reviewer1","original_sha256":digest,"theorem":"fixture","replay":deepcopy(original)}
        def sign(p):return hmac.new(key,canonical(p),hashlib.sha256).hexdigest()
        for _ in range(2):
            result=record(c,original,payload,sign(payload),"reviewer1",key,compiler)
            self.assertTrue(result["reviewer_credential_authenticated"])
            self.assertFalse(result["formal_proof_verified"])
        self.assertEqual(len(summary(c,digest)["recorded_receipts"]),1)
        with self.assertRaises(ValueError):
            record(c,original,payload,"invalid","reviewer1",key,compiler)
        with self.assertRaises(ValueError):
            record(c,original,payload,sign(payload),"reviewer1",key,key)
        changed=deepcopy(payload)
        changed["theorem"]="other"
        with self.assertRaises(ValueError):
            record(c,original,changed,sign(changed),"reviewer1",key,compiler)
        self.assertEqual(len(summary(c,digest)["recorded_receipts"]),1)
