import copy
import json
import unittest
from reviewed_backlog_evidence import load_archive, validate, MANIFEST, ARCHIVE


class ReviewedBacklogEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.items=json.loads(MANIFEST.read_text(encoding="utf-8"))["items"]
        self.batch=load_archive()
        self.receipts={r["artifact"]:r for r in self.batch["results"]}

    def job(self,item):
        return dict(artifact=item["artifact"],mission=item["mission"],proof=item["proof"],
                    target_sha256=item["target_sha256"],
                    source=dict(target=item["target"],toolchain=item["toolchain"]))

    def test_all_original_receipts_match_exact_sources(self):
        outcomes={}
        for item in self.items:
            result=validate(item,self.receipts[item["artifact"]],self.job(item))
            self.assertFalse(result["formal_proof_verified"])
            self.assertFalse(result["novelty_verified"])
            outcomes[result["outcome"]]=outcomes.get(result["outcome"],0)+1
        self.assertEqual(outcomes,{"passed":15,"failed":3,"rejected":1})

    def test_archive_tampering_rejected(self):
        encoded=ARCHIVE.read_text(encoding="ascii").strip()
        with self.assertRaises(ValueError):
            load_archive(("B" if encoded[0]=="A" else "A")+encoded[1:])

    def test_proof_or_receipt_tampering_rejected(self):
        item=next(i for i in self.items if self.receipts[i["artifact"]]["receipt"]["outcome"]=="passed")
        receipt=self.receipts[item["artifact"]]
        for key,value in (("network_isolated",False),("file_sha256","0"*64),("log_sha256","0"*64),("theorems",[])):
            changed=copy.deepcopy(receipt)
            changed["receipt"][key]=value
            with self.assertRaises(ValueError):
                validate(item,changed,self.job(item))
        with self.assertRaises(ValueError):
            validate(item,receipt,dict(self.job(item),proof="by trivial"))
