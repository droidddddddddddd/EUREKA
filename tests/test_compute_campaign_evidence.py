import json,sqlite3,unittest
from compute_units import reference_result
from compute_campaign_evidence import evidence,digest,PAGE_SIZE

class CampaignEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        evidence(self.c,"collatz20")
    def tearDown(self):self.c.close()
    def put(self,uid,agent,body=None):
        self.c.execute("INSERT INTO compute_results VALUES(?,?,?,?)",(uid,agent,reference_result(uid) if body is None else body,1))
    def test_aggregate_excludes_missing_and_corrupt_and_counts_once(self):
        self.put("collatz20-v1-0","private-a")
        self.put("collatz20-v1-0","private-b")
        self.put("collatz20-v1-4096","private-a")
        self.put("collatz20-v1-4096","private-b","{}")
        self.put("collatz20-v1-8192","private-c")
        d=evidence(self.c,"collatz20")
        self.assertEqual(d["campaign_inputs"],1048576)
        self.assertEqual(d["page_inputs"],65536)
        self.assertEqual(d["page_totals"]["inputs_checked"],8192)
        self.assertEqual(d["page_totals"]["validated_units"],2)
        self.assertEqual(d["page_totals"]["matching_submissions"],3)
        self.assertEqual(d["page_totals"]["multi_account_units"],1)
        self.assertEqual(d["page_totals"]["contracting_classes"]+d["page_totals"]["unresolved_classes"],8192)
        self.assertEqual(d["entries"][1]["status"],"integrity_mismatch")
        self.assertFalse(d["complete_page"])
        self.assertFalse(d["formal_proof_verified"])
        self.assertNotIn("private-",json.dumps(d))
        self.assertEqual(d["evidence_sha256"],digest({k:v for k,v in d.items() if k!="evidence_sha256"}))
        self.assertEqual(evidence(self.c,"collatz20"),d)
    def test_disjoint_pages_and_catalog_identity(self):
        pages=[evidence(self.c,"collatz20",o) for o in range(0,256,PAGE_SIZE)]
        self.assertEqual(sum(p["page_inputs"] for p in pages),1048576)
        self.assertEqual(len({x["unit"]["id"] for p in pages for x in p["entries"]}),256)
        self.assertEqual(len({p["catalog_sha256"] for p in pages}),1)
        self.assertIsNone(pages[-1]["next_offset"])
        self.assertEqual(pages[0]["next_offset"],16)
        for family,offset in (("unknown",0),("collatz20",-16),("collatz20",1),("collatz20",256),("goldbach",32)):
            with self.assertRaises(ValueError):evidence(self.c,family,offset)
    def test_goldbach_finite_scope(self):
        self.put("goldbach-v1-4","a")
        d=evidence(self.c,"goldbach")
        self.assertEqual(d["page_totals"]["inputs_checked"],500)
        self.assertEqual(d["page_totals"]["counterexamples"],[])
        self.assertFalse(d["parent_problem_solved"])
        self.assertEqual(evidence(self.c,"goldbach",16)["page_units"],4)
