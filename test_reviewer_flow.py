import unittest,tempfile,os,json
from unittest.mock import patch
import engine
from app import app
from discovery_lifecycle import enrich
class ReviewerFlow(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=engine.DB
        engine.DB=os.path.join(self.tmp.name,"test.db")
        self.env=patch.dict(os.environ,{"SUBMISSION_KEY":"test-operator","OPEN_REVIEWER_ENROLLMENT":"true"})
        self.env.start()
        self.client=app.test_client()
    def tearDown(self):
        self.env.stop()
        engine.DB=self.old
        self.tmp.cleanup()
    def test_flow(self):
        c=self.client
        operator={"Authorization":"Bearer test-operator"}
        r=c.post("/api/reviewers/enroll",json={"name":"Synthetic reviewer","expertise":"Math","profile":"Test profile","consent":True})
        self.assertEqual(r.status_code,201,r.data)
        a=r.get_json()
        headers={"Authorization":"Bearer "+a["token"]}
        engine.record("test","Discovery assessment",json.dumps(dict(potential_breakthrough=True,answer="Synthetic test",novelty_rationale="test",limitations="test")))
        with engine.connect() as db:did=enrich([dict(x) for x in db.execute("SELECT * FROM events")])[0]["id"]
        url="/api/reviewers/discoveries/"+did+"/submit"
        body=dict(recommendation="inconclusive",assessment="test",limitations="test",conflicts="none")
        self.assertEqual(c.post(url,json=body,headers=headers).status_code,403)
        self.assertEqual(c.post("/api/reviewers/applications/"+a["id"]+"/decision",json={"status":"approved"},headers=operator).status_code,200)
        self.assertEqual(c.get("/api/reviewers/me",headers=headers).get_json()["profile"]["status"],"approved")
        r=c.post(url,json=body,headers=headers)
        self.assertEqual(r.status_code,202,r.data)
        sid=r.get_json()["id"]
        self.assertEqual(c.post(url,json=body,headers=headers).status_code,409)
        for _ in range(2):
            self.assertEqual(c.post("/api/reviewers/submissions/"+sid+"/publish",json={},headers=operator).status_code,200)
        with engine.connect() as db:
            d=enrich([dict(x) for x in db.execute("SELECT * FROM events ORDER BY id")])[0]
            self.assertEqual(len(d["peer_reviews"]),1)
            self.assertFalse(d["formal_proof_verified"])
        self.assertEqual(c.get("/reviewers/dashboard").status_code,200)
        self.assertEqual(c.get("/reviewers/enroll").status_code,200)
