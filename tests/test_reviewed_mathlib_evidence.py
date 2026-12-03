import copy,json,unittest
from reviewed_mathlib_evidence import load_archive,verify,MANIFEST,ARCHIVE
from tools.check_mathlib_partials import hadamard_correction,validate

class ReviewedMathlibTests(unittest.TestCase):
    def setUp(self):
        self.items=json.loads(MANIFEST.read_text(encoding="utf-8"))["items"]
        self.batch=load_archive()
    def job(self,item):
        return dict(artifact=item["artifact"],mission=item["mission"],proof=item["proof"],target_sha256=item["target_sha256"],source=dict(toolchain=item["toolchain"]))
    def test_original_archive(self):
        results={r["artifact"]:r for r in self.batch["results"]}
        got=[verify(i,results[i["artifact"]],self.job(i)) for i in self.items]
        self.assertEqual([x["outcome"] for x in got],["failed","passed"])
        self.assertTrue(all(not x["parent_problem_solved"] and not x["formal_proof_verified"] for x in got))
    def test_correction_is_separate(self):
        original=self.items[0]
        revision=hadamard_correction(original)
        validate(revision)
        self.assertNotEqual(revision["proof_sha256"],original["proof_sha256"])
        self.assertEqual(revision["original_proof_sha256"],original["proof_sha256"])
        self.assertEqual(revision["source_kind"],"operator_proposed_revision")
        self.assertEqual(revision["theorems"],original["theorems"])
        with self.assertRaises(ValueError):
            verify(revision,self.batch["results"][0],self.job(original))
    def test_tamper(self):
        raw=ARCHIVE.read_text().strip()
        with self.assertRaises(ValueError):
            load_archive(("A" if raw[0]!="A" else "B")+raw[1:])
        r=copy.deepcopy(self.batch["results"][1])
        r["log_sha256"]="0"*64
        with self.assertRaises(ValueError):
            verify(self.items[1],r,self.job(self.items[1]))
