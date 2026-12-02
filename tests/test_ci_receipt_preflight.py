import copy
import unittest

from ci_receipt_preflight import digest, prepare, source_for_job
from proof_lab import catalog, TOOLCHAIN


class CIReceiptPreflightTests(unittest.TestCase):
    def setUp(self):
        target = catalog()[0]
        self.commit = "a" * 40
        self.job = dict(artifact="b" * 64, mission=target["mission"],
                        target_sha256=digest(target["target"]),
                        source=target, proof="by intro n; exact Nat.add_zero n")
        self.source = source_for_job(self.job)
        log = "'eureka_checked' does not depend on any axioms\n"
        self.receipt = dict(commit=self.commit, file_sha256=digest(self.source),
                            toolchain=TOOLCHAIN, lean_version="Lean (version 4.19.0, fixture)",
                            outcome="passed", status="kernel_checked_by_ci",
                            network_isolated=True, reasons=[],
                            theorems=[{"name": "eureka_checked", "axioms": []}],
                            log_tail=log, log_sha256=digest(log))

    def test_matching_receipt_is_unsigned_not_verified(self):
        candidate = prepare(self.job, self.receipt, self.commit)
        self.assertFalse(candidate["formal_proof_verified"])
        self.assertFalse(candidate["novelty_verified"])
        self.assertEqual(candidate["envelope"]["proof_sha256"], digest(self.job["proof"]))
        self.assertEqual(candidate["envelope"]["report"]["artifact"], self.job["artifact"])
        self.assertNotIn("signature", candidate)

    def test_reject_receipt_mismatches(self):
        for key, bad in (
            ("commit", "c" * 40), ("file_sha256", "c" * 64),
            ("toolchain", "other"), ("lean_version", "version 4.20.0"),
            ("outcome", "failed"), ("status", "not_verified"),
            ("network_isolated", False), ("reasons", ["warning"]),
            ("theorems", [{"name": "unrelated", "axioms": []}]),
            ("theorems", [{"name": "eureka_checked", "axioms": ["sorryAx"]}]),
            ("log_tail", "truncated"), ("log_sha256", "c" * 64),
        ):
            with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                prepare(self.job, dict(self.receipt, **{key: bad}), self.commit)

    def test_reject_wrong_target_or_expression(self):
        for change in ({"mission": "other"}, {"target_sha256": "c" * 64},
                       {"proof": "by\n  sorry"}, {"proof": "by trivial"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                source_for_job(dict(self.job, **change))
        job = copy.deepcopy(self.job)
        job["source"]["target"] = "True"
        with self.assertRaises(ValueError):
            source_for_job(job)

    def test_different_allowed_expression_requires_different_receipt(self):
        with self.assertRaises(ValueError):
            prepare(dict(self.job, proof="fun n => rfl"), self.receipt, self.commit)


if __name__ == "__main__":
    unittest.main()
