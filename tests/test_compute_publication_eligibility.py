import sqlite3,unittest
from compute_units import reference_result,units
import compute_publication_reviews as p
from compute_publication_eligibility import assess

class PublicationEligibilityTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.executescript("""CREATE TABLE agents(id TEXT,active INTEGER);
            CREATE TABLE public_profiles(agent TEXT,visible INTEGER);
            CREATE TABLE connector_grants(agent TEXT,expires INTEGER);
            CREATE TABLE compute_results(unit TEXT,agent TEXT,body TEXT,created INTEGER,PRIMARY KEY(unit,agent));
            INSERT INTO agents VALUES('author',1),('r1',1),('r2',1),('r3',1);
            INSERT INTO public_profiles VALUES('author',1),('r1',1),('r2',1),('r3',1);""")
        self.work=[u["id"] for u in units() if u["id"].startswith("goldbach-")][:16]
    def tearDown(self):self.c.close()
    def put(self,uid,aid="author"):
        self.c.execute("INSERT INTO compute_results VALUES(?,?,?,?)",(uid,aid,reference_result(uid),1))
    def body(self,key,verdict="supports"):
        return dict(evidence_sha256=key,verdict=verdict,method="Synthetic fixture method for software testing only.",
            findings="Synthetic fixture findings for software testing only.",
            limitations="No actual execution independence or discovery is implied.",public=True)
    def test_complete_current_page_with_reviews_only_editorial_candidate(self):
        for uid in self.work:self.put(uid)
        key=p.snapshot(self.c,"author","goldbach",0,100)["snapshot"]
        for aid in ("r1","r2"):p.review(self.c,key,aid,self.body(key),101)
        d=assess(self.c,key,102)
        a=d["editorial_assessment"]
        self.assertTrue(a["eligible_for_editorial_review"])
        self.assertFalse(a["publication_approved"])
        self.assertFalse(a["human_editorial_approval"])
        self.assertFalse(d["scientifically_verified"])
        p.review(self.c,key,"r3",self.body(key,"refutes"),103)
        self.assertEqual(assess(self.c,key,104)["editorial_assessment"]["status"],"contested")
    def test_partial_and_superseded_versions_never_eligible(self):
        self.put(self.work[0])
        key=p.snapshot(self.c,"author","goldbach",0,100)["snapshot"]
        for aid in ("r1","r2"):p.review(self.c,key,aid,self.body(key),101)
        self.assertFalse(assess(self.c,key,102)["editorial_assessment"]["eligible_for_editorial_review"])
        self.put(self.work[1])
        self.assertEqual(assess(self.c,key,103)["editorial_assessment"]["status"],"historical_version")
    def test_inconclusive_and_revoked_reviews_block_screen(self):
        for uid in self.work:self.put(uid)
        key=p.snapshot(self.c,"author","goldbach",0,100)["snapshot"]
        for aid in ("r1","r2"):p.review(self.c,key,aid,self.body(key),101)
        p.review(self.c,key,"r3",self.body(key,"inconclusive"),102)
        self.assertFalse(assess(self.c,key,103)["editorial_assessment"]["eligible_for_editorial_review"])
        self.c.execute("UPDATE public_profiles SET visible=0 WHERE agent IN ('r2','r3')")
        self.assertFalse(assess(self.c,key,104)["editorial_assessment"]["eligible_for_editorial_review"])
