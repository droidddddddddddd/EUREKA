import copy
import json
import unittest

from proof_lab import catalog, TOOLCHAIN
from reviewed_ci_evidence import HEADER, MANIFEST, SOURCE, digest, validate_batch


class ReviewedCIEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.source = SOURCE.read_bytes().decode("utf-8")
        self.jobs = []
        targets = {digest(t["target"]):t for t in catalog()}
        for item in self.manifest["items"]:
            block = self.source.split("-- Artifact " + item["artifact"] + "\n",1)[1]
            target_hash, remainder = block.split("\n",1)
            target_hash = target_hash.removeprefix("-- Target digest ")
            target = targets[target_hash]
            proof = remainder.split("\ntheorem " + item["wrapper"] + " : ",1)[0]
            self.jobs.append(dict(artifact=item["artifact"], mission=target["mission"],
                                  source=target, target_sha256=target_hash, proof=proof))

    def test_real_archived_receipt_matches_source_and_target(self):
        results = validate_batch(self.manifest,self.source,self.jobs)
        self.assertEqual(len(results),5)
        self.assertTrue(all(x["status"]=="kernel_checked_by_reviewed_ci" for x in results))
        self.assertTrue(all(not x["formal_proof_verified"] and not x["novelty_verified"] for x in results))

    def test_wrong_proof_or_target_rejected(self):
        for key, value in (("proof","by trivial"),("target_sha256","0"*64),("mission","other")):
            jobs=copy.deepcopy(self.jobs)
            jobs[0][key]=value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_batch(self.manifest,self.source,jobs)

    def test_modified_receipt_rejected(self):
        for key,value in (("network_isolated",False),("file_sha256","0"*64),("log_sha256","0"*64),("theorems",[]),("toolchain","other")):
            m=copy.deepcopy(self.manifest)
            m["receipt"][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                validate_batch(m,self.source,self.jobs)
