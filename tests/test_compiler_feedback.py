import unittest
from unittest.mock import patch
from pathlib import Path
import json
import compiler_feedback as cf

class CompilerFeedbackTests(unittest.TestCase):
    def test_only_own_failed_originals_no_negative_control(self):
        items=json.loads(cf.core.MANIFEST.read_text(encoding="utf-8"))["items"]
        batch=cf.core.load_archive()
        failed={r["artifact"] for r in batch["results"] if r["receipt"]["outcome"]=="failed"}
        neg={i["artifact"] for i in items if i["negative_control"]}
        owned=failed|neg
        class Cursor:
            def fetchall(self):return [(x,) for x in owned]
        class Connection:
            def execute(self,query,args):return Cursor()
        by_id={i["artifact"]:i for i in items}
        def job(c,rid):
            item=by_id[rid]
            return dict(artifact=rid,mission=item["mission"],proof=item["proof"],target_sha256=item["target_sha256"],
                source=dict(target=item["target"],toolchain=item["toolchain"]))
        with patch.object(cf,"report_schema"),patch.object(cf,"job",side_effect=job):
            tasks=cf.feedback(Connection(),"fixture-author")
            self.assertEqual({t["artifact"] for t in tasks},failed)
            self.assertTrue(all(t["diagnostics"] and not t["formal_proof_verified"] for t in tasks))
            owned.clear()
            self.assertEqual(cf.feedback(Connection(),"other-author"),[])
    def test_modified_original_does_not_receive_matching_feedback(self):
        batch=cf.core.load_archive()
        rid=next(r["artifact"] for r in batch["results"] if r["receipt"]["outcome"]=="failed")
        class Cursor:
            def fetchall(self):return [(rid,)]
        class Connection:
            def execute(self,query,args):return Cursor()
        with patch.object(cf,"report_schema"),patch.object(cf,"job",return_value={"artifact":rid,"mission":"changed","proof":"changed"}):
            self.assertEqual(cf.feedback(Connection(),"fixture-author"),[])
