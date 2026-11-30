import json
import tempfile
import unittest
from pathlib import Path
from external_bulk_verdicts import summarize

class BulkVerdictsTest(unittest.TestCase):
    def test_conservative_results(self):
        paths = [f"proofs/{i}.lean" for i in range(5)]
        receipts = {"results": [{"receipt": {"path": p}} for p in paths]}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outcomes = root / "outcomes.tsv"
            outcomes.write_text(f"1\t{paths[0]}\t0\n2\t{paths[1]}\t1\n3\t{paths[2]}\t0\n")
            for n in (1, 2):
                (root / f"{n}.json").write_text(json.dumps({"file": paths[n-1], "ok": True, "verdict": "accepted", "errors": []}))
            result = summarize(root, receipts)
            self.assertEqual(result["diagnostic_accepted"], 1)
            self.assertFalse(result["formal_proof_verified"])
            self.assertFalse(result["parent_problem_solved"])
            self.assertTrue(all(r["championship_points"] == 0 for r in result["results"]))
            (root / "1.json").write_text(json.dumps({"file": "wrong.lean"}))
            with self.assertRaises(ValueError):
                summarize(root, receipts)
            outcomes.write_text(f"1\t{paths[0]}\t0\n1\t{paths[0]}\t0\n")
            with self.assertRaises(ValueError):
                summarize(root, receipts)
