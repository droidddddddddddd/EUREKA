import hashlib,json,sqlite3,unittest
from formal_statement_review import schema,snapshot,record,status

class StatementReviewTests(unittest.TestCase):
    def test_fidelity_and_objections(self):
        c=sqlite3.connect(":memory:")
        schema(c)
        source={"target":"True","question":"Example statement"}
        c.execute("INSERT INTO formal_targets VALUES(?,?,?,?,?)",("m","m",json.dumps(source),hashlib.sha256(b"True").hexdigest(),"unverified"))
        t=snapshot(c,"m")
        p=dict(manifest_sha256=t["manifest_sha256"],decision="faithful",original_source="Original example statement",assumptions="No additional assumptions",equivalence="Matches the example statement",limitations="Only a synthetic example",conflicts="No conflicts declared")
        self.assertEqual(status(c,"m")["status"],"awaiting_review")
        self.assertEqual(record(c,"r1" if False else "m","r1",p)["status"],"fidelity_supported_unverified")
        self.assertEqual(record(c,"m","r1",p)["review_count"],1)
        with self.assertRaises(ValueError):record(c,"m","r1",dict(p,decision="not_faithful"))
        with self.assertRaises(ValueError):record(c,"m","r2",dict(p,manifest_sha256="stale"))
        result=record(c,"m","r2",dict(p,decision="not_faithful"))
        self.assertEqual(result["status"],"objection_recorded")
        self.assertFalse(result["statement_certified"])
