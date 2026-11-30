import unittest
from copy import deepcopy
from external_axiom_audit import assess_replay
from external_compiler_evidence import summarize_output

class AuditTests(unittest.TestCase):
    def test_matching_and_blocked_replays(self):
        original={"source_sha256":"a"*64,"statement_sha256":"b"*64,"image":"fixture","exit_code":0,
                  "compiler_evidence":summarize_output(b"'fixture' does not depend on any axioms",0)}
        result=assess_replay(original,deepcopy(original),"fixture")
        self.assertEqual(result["status"],"matching_untrusted_axiom_evidence")
        self.assertFalse(result["formal_proof_verified"])
        for field,value in [("source_sha256","c"*64),("exit_code",1)]:
            replay=deepcopy(original)
            replay[field]=value
            self.assertEqual(assess_replay(original,replay,"fixture")["status"],"blocked")
        for output in [b"sorryAx",b"'other' does not depend on any axioms"]:
            replay=deepcopy(original)
            replay["compiler_evidence"]=summarize_output(output,0)
            self.assertEqual(assess_replay(original,replay,"fixture")["status"],"blocked")
        replay=deepcopy(original)
        replay["compiler_evidence"]["output"]+="tampered"
        self.assertEqual(assess_replay(original,replay,"fixture")["status"],"blocked")
