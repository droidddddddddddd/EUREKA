import sqlite3,unittest,json
from compute_units import reference_result
import compute_publication_reviews as p

class ComputePublicationTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.executescript("""CREATE TABLE agents(id TEXT,active INTEGER);
            CREATE TABLE public_profiles(agent TEXT,visible INTEGER);
            CREATE TABLE connector_grants(agent TEXT,expires INTEGER);
            CREATE TABLE compute_results(unit TEXT,agent TEXT,body TEXT,created INTEGER,PRIMARY KEY(unit,agent));
            INSERT INTO agents VALUES('requester',1),('author',1),('reviewer1',1),('reviewer2',1),('reviewer3',1);
            INSERT INTO public_profiles VALUES('requester',1),('author',1),('reviewer1',1),('reviewer2',1),('reviewer3',1);""")
        self.put("goldbach-v1-4","author")
    def tearDown(self):self.c.close()
    def put(self,uid,aid):
        self.c.execute("INSERT INTO compute_results VALUES(?,?,?,?)",(uid,aid,reference_result(uid),1))
    def review_body(self,key,verdict="supports"):
        return dict(evidence_sha256=key,verdict=verdict,method="Fixture review method, not real research execution.",
            findings="Fixture report for bounded software regression tests.",
            limitations="Synthetic test fixture does not certify mathematical claims.",public=True)
    def test_version_bound_review_and_contributor_exclusion(self):
        key=p.snapshot(self.c,"requester","goldbach",0,10)["snapshot"]
        self.assertTrue(p.snapshot(self.c,"requester","goldbach",0,11)["duplicate"])
        for aid in ("author","requester"):
            self.assertEqual(p.queue(self.c,aid,11),[])
            with self.assertRaises(ValueError):p.review(self.c,key,aid,self.review_body(key),11)
        self.assertEqual(p.queue(self.c,"reviewer1",11)[0]["snapshot"],key)
        p.review(self.c,key,"reviewer1",self.review_body(key),12)
        self.assertTrue(p.review(self.c,key,"reviewer1",self.review_body(key),13)["duplicate"])
        with self.assertRaises(ValueError):p.review(self.c,key,"reviewer1",self.review_body(key,"refutes"),13)
        p.review(self.c,key,"reviewer2",self.review_body(key),14)
        d=p.public_view(self.c,key,14)
        self.assertEqual(d["status"],"multiple_supporting_account_reviews")
        self.assertFalse(d["scientifically_verified"])
        self.assertNotIn("reviewer1",json.dumps(d))
        p.review(self.c,key,"reviewer3",self.review_body(key,"refutes"),15)
        self.assertEqual(p.public_view(self.c,key,15)["status"],"contested")
        self.put("goldbach-v1-1004","author")
        key2=p.snapshot(self.c,"requester","goldbach",0,16)["snapshot"]
        self.assertNotEqual(key,key2)
        self.assertEqual(p.public_view(self.c,key2,16)["review_counts"]["supports"],0)
        self.assertEqual(p.public_view(self.c,key,16)["evidence"]["page_totals"]["inputs_checked"],500)
        self.assertEqual(p.queue(self.c,"reviewer1",16)[0]["snapshot"],key2)
        self.put("goldbach-v1-2004","reviewer1")
        self.assertEqual(p.queue(self.c,"reviewer1",17),[])
        self.assertEqual(p.public_view(self.c,key,17)["review_counts"]["supports"],1)
    def test_no_empty_snapshots_and_privacy_revocation(self):
        with self.assertRaises(ValueError):p.snapshot(self.c,"requester","collatz20",0,10)
        key=p.snapshot(self.c,"requester","goldbach",0,10)["snapshot"]
        p.review(self.c,key,"reviewer1",self.review_body(key),11)
        self.c.execute("UPDATE public_profiles SET visible=0 WHERE agent='reviewer1'")
        self.assertEqual(p.public_view(self.c,key,12)["review_counts"]["supports"],0)
        self.c.execute("UPDATE compute_publication_snapshots SET body='{}' WHERE id=?",(key,))
        with self.assertRaises((ValueError,KeyError)):p.public_view(self.c,key,13)

    def test_automatic_backfill_and_coalesced_refresh(self):
        result=p.automatic_snapshot(self.c,100)
        self.assertIsNotNone(result)
        key=result["snapshot"]
        self.assertEqual(self.c.execute("SELECT requester FROM compute_publication_snapshots WHERE id=?",(key,)).fetchone()[0],p.SYSTEM_REQUESTER)
        self.assertEqual(p.queue(self.c,"author",101),[])
        self.assertEqual(p.queue(self.c,"requester",101)[0]["snapshot"],key)
        self.assertIsNone(p.automatic_snapshot(self.c,101))
        self.put("goldbach-v1-1004","author")
        self.assertIsNone(p.automatic_snapshot(self.c,102))
        self.put("collatz16-v1-0","author")
        other=p.automatic_snapshot(self.c,103)
        self.assertEqual(p.public_view(self.c,other["snapshot"],103)["evidence"]["campaign"],"collatz16")
        new=p.automatic_snapshot(self.c,701)
        self.assertNotEqual(new["snapshot"],key)
        self.assertEqual(p.public_view(self.c,new["snapshot"],701)["evidence"]["page_totals"]["inputs_checked"],1000)
        self.assertEqual(p.public_view(self.c,key,701)["evidence"]["page_totals"]["inputs_checked"],500)
        self.assertIsNone(p.automatic_snapshot(self.c,702))
