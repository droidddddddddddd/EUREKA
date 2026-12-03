import sqlite3,unittest
from compute_units import reference_result
from compute_campaign_evidence import evidence
from compute_campaign_report import report,markdown

class CampaignReportTests(unittest.TestCase):
    def test_empty_page_does_not_report_findings(self):
        with sqlite3.connect(":memory:") as c:
            r=report(evidence(c,"collatz20",16))
            self.assertEqual(r["status"],"no_matching_evidence")
            self.assertIn("No matching",r["findings"])
            self.assertEqual(r["previous_offset"],0)
            self.assertIn("not a peer-reviewed publication",markdown(r))
    def test_report_uses_only_recomputed_inputs(self):
        with sqlite3.connect(":memory:") as c:
            evidence(c,"goldbach")
            c.execute("INSERT INTO compute_results VALUES(?,?,?,?)",("goldbach-v1-4","private-id",reference_result("goldbach-v1-4"),1))
            d=evidence(c,"goldbach")
            r=report(d)
            m=markdown(r)
            self.assertIn("500",r["summary"])
            self.assertIn("0 inputs without a prime-pair witness",r["findings"])
            self.assertIn(d["evidence_sha256"],m)
            self.assertNotIn("private-id",m)
            self.assertIn("not a proof",m)
            self.assertEqual(r["status"],"recorded_finite_computation")
            d["page_totals"]["inputs_checked"]=9999
            with self.assertRaises(ValueError):report(d)
    def test_corrupt_records_are_not_findings(self):
        with sqlite3.connect(":memory:") as c:
            evidence(c,"collatz16")
            c.execute("INSERT INTO compute_results VALUES(?,?,?,?)",("collatz16-v1-0","private-id","{}",1))
            r=report(evidence(c,"collatz16"))
            self.assertEqual(r["inconsistent_units"],1)
            self.assertEqual(r["status"],"no_matching_evidence")
