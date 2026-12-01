import unittest
import scientific_provers as p

class ProverTests(unittest.TestCase):
    def setUp(self):
        self.job=dict(artifact="a"*64,target_sha256="b"*64,prover="lean4",toolchain="lean-4.19.0",checker_revision="c"*40)
        self.report=dict(self.job,outcome="passed",log_sha256="d"*64)
    def test_no_certification(self):
        r=p.assess_report(self.job,self.report)
        self.assertFalse(r["formal_proof_verified"])
        self.assertFalse(r["execution_verified"])
        self.assertTrue(all(not x["unified_execution_enabled"] for x in p.capabilities()))
    def test_mismatch(self):
        for key,value in (("prover","rocq"),("target_sha256","e"*64),("checker_revision","e"*40)):
            with self.assertRaises(ValueError):p.assess_report(self.job,dict(self.report,**{key:value}))
    def test_invalid_job(self):
        with self.assertRaises(ValueError):p.validate_job(dict(self.job,prover="unknown"))
        with self.assertRaises(ValueError):p.validate_job(dict(self.job,checker_revision="main"))
