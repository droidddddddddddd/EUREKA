import unittest,sqlite3,hashlib,hmac
from unittest.mock import patch
from independent_proof_audit import record,status
from trusted_proof_receipts import canonical

class AuditTests(unittest.TestCase):
    def test_replay_and_disagreement(self):
        c=sqlite3.connect(":memory:")
        artifact="a"*64
        j=dict(proof="fun n => rfl",target_sha256="b"*64,source={"toolchain":"leanprover/lean4:v4.19.0"})
        original=dict(status="ready_for_independent_replay",report={"outcome":"passed"})
        key=b"a"*32
        checker=b"b"*32
        p=dict(artifact=artifact,auditor="audit1",revision="c"*40,proof_sha256=hashlib.sha256(j["proof"].encode()).hexdigest(),target_sha256=j["target_sha256"],toolchain=j["source"]["toolchain"],outcome="passed",log="'eureka_checked' does not depend on any axioms")
        def sign(p):return hmac.new(key,canonical(p),hashlib.sha256).hexdigest()
        with patch("independent_proof_audit.inspect",return_value=original),patch("independent_proof_audit.job",return_value=j):
            with self.assertRaises(ValueError):record(c,p,sign(p),"audit1",key,key,p["revision"])
            with self.assertRaises(ValueError):record(c,p,"bad","audit1",key,checker,p["revision"])
            bad=dict(p,proof_sha256="0"*64)
            with self.assertRaises(ValueError):record(c,bad,sign(bad),"audit1",key,checker,p["revision"])
            bad=dict(p,log="sorryAx")
            with self.assertRaises(ValueError):record(c,bad,sign(bad),"audit1",key,checker,p["revision"])
            r=record(c,p,sign(p),"audit1",key,checker,p["revision"])
            self.assertEqual(r["status"],"matching_authenticated_replay")
            self.assertFalse(r["formal_proof_verified"])
            self.assertEqual(record(c,p,sign(p),"audit1",key,checker,p["revision"])["replay_count"],1)
            bad=dict(p,outcome="failed",log="error")
            with self.assertRaises(ValueError):record(c,bad,sign(bad),"audit1",key,checker,p["revision"])
            other=dict(bad,auditor="audit2")
            self.assertEqual(record(c,other,sign(other),"audit2",key,checker,p["revision"])["status"],"disputed")
