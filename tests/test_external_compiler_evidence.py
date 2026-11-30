import unittest
from external_compiler_evidence import summarize_output, MAX_LOG_BYTES

class CompilerEvidenceTests(unittest.TestCase):
    def test_success_is_not_certification(self):
        r=summarize_output(b"fixture does not depend on any axioms",0)
        self.assertTrue(r["compiler_success"])
        self.assertFalse(r["formal_proof_verified"])
        self.assertTrue(r["axiom_audit_required"])
    def test_holes_and_failure(self):
        r=summarize_output(b"depends on axioms: [sorryAx]",0)
        self.assertIn("sorryAx",r["possible_unproven_assumptions"])
        self.assertFalse(r["formal_proof_verified"])
        self.assertFalse(summarize_output(b"error",1)["compiler_success"])
    def test_bounded_output(self):
        r=summarize_output(b"x"*(MAX_LOG_BYTES+1),0)
        self.assertTrue(r["output_truncated"])
        self.assertEqual(len(r["output"]),MAX_LOG_BYTES)
        self.assertEqual(r["championship_points"],0)
