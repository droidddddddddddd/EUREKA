import sqlite3,unittest
from unittest.mock import patch
from publication_approval import record,summary
class EditorialTests(unittest.TestCase):
    def test_review_gate(self):
        c=sqlite3.connect(":memory:")
        active={"r1":True,"r2":True}
        d={"sha256":"a"*64}
        p=dict(draft_sha256=d["sha256"],decision="recommend_further_review",methodology="Methodology inspected",evidence="Evidence inspected",limitations="Limitations documented",conflicts="No conflicts declared")
        with patch("publication_approval.draft",return_value=d),patch("publication_approval.credentials",side_effect=lambda c,r:{"operator_supported":active.get(r,False)}):
            self.assertEqual(summary(c,"m","c")["status"],"awaiting_editorial_review")
            with self.assertRaises(ValueError):record(c,"m","c","unknown",p)
            self.assertEqual(record(c,"m","c","r1",p)["status"],"recommended_for_further_review")
            self.assertEqual(record(c,"m","c","r1",p)["active_assessments"],1)
            with self.assertRaises(ValueError):record(c,"m","c","r1",dict(p,decision="reject"))
            self.assertEqual(record(c,"m","c","r2",dict(p,decision="reject"))["status"],"objections_require_resolution")
            active["r1"]=False
            self.assertEqual(summary(c,"m","c")["active_assessments"],1)
            d["sha256"]="b"*64
            self.assertEqual(summary(c,"m","c")["active_assessments"],0)
            with self.assertRaises(ValueError):record(c,"m","c","r2",p)
            self.assertFalse(summary(c,"m","c")["publication_eligible"])
