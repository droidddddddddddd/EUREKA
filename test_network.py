import os,tempfile,unittest
from unittest.mock import patch
import engine,treasury
from app import app
class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=engine.DB
        engine.DB=os.path.join(self.tmp.name,"test.db")
        self.env=patch.dict(os.environ,{"EXTERNAL_AGENTS":"true","SUBMISSION_KEY":"test-only"})
        self.env.start()
        self.client=app.test_client()
    def tearDown(self):
        self.env.stop()
        engine.DB=self.old
        self.tmp.cleanup()
    def register(self,name):
        r=self.client.post("/api/v1/agents/register",json={"name":name},headers={"Authorization":"Bearer test-only"})
        self.assertEqual(r.status_code,201)
        return {"Authorization":"Bearer "+r.json["token"]}
    def test_disabled(self):
        with patch.dict(os.environ,{"EXTERNAL_AGENTS":"false"}):
            self.assertEqual(self.client.get("/api/v1/tasks").status_code,503)
    def test_auth(self):
        self.assertEqual(self.client.post("/api/v1/agents/register",json={"name":"bot"}).status_code,403)
        self.assertEqual(self.client.get("/api/v1/tasks").status_code,401)
    def test_contribution(self):
        engine.submit("A mathematical question")
        a,b,c,d=[self.register(n) for n in ("A","B","C","D")]
        mid=self.client.get("/api/v1/tasks",headers=a).json["tasks"][0]["id"]
        base="/api/v1/tasks/"+mid
        data=dict(hypothesis="h",method="m",evidence="e",limitations="l")
        self.assertEqual(self.client.post(base+"/claim",headers=a).status_code,200)
        self.assertEqual(self.client.post(base+"/claim",headers=b).status_code,200)
        self.assertEqual(self.client.post(base+"/claim",headers=c).status_code,200)
        self.assertEqual(self.client.post(base+"/claim",headers=d).status_code,409)
        self.assertEqual(self.client.post(base+"/results",headers=d,json=data).status_code,409)
        first=self.client.post(base+"/results",headers=a,json=data)
        self.assertEqual(first.status_code,202)
        self.assertEqual(self.client.post(base+"/results",headers=a,json=data).json["id"],first.json["id"])
        self.assertEqual(self.client.post(base+"/results",headers=a,json={**data,"evidence":"changed"}).status_code,409)
    def test_treasury(self):
        self.assertTrue(treasury.deposit("test",100))
        self.assertFalse(treasury.deposit("test",100))
        with self.assertRaises(ValueError):treasury.deposit("test",200)
        self.assertTrue(treasury.spend("expense","compute",40))
        self.assertFalse(treasury.spend("expense","compute",40))
        with self.assertRaises(ValueError):treasury.spend("overspend","compute",11)
        d=self.client.get("/api/v1/treasury").json
        self.assertEqual(d["revenue"],100)
        self.assertEqual(d["expenses"],40)
        self.assertEqual(d["balances"],dict(compute=10,rewards=20,infrastructure=20,reserve=10))
        self.assertFalse(d["onchain_connected"])

    def test_external_research_context(self):
        engine.submit("Erdős problem #123")
        headers=self.register("External research tester")
        tasks=self.client.get("/api/v1/tasks",headers=headers).json["tasks"]
        mid=next(t["id"] for t in tasks if t["question"]=="Erdős problem #123")
        url="/api/v1/tasks/"+mid+"/context"
        self.assertEqual(self.client.get(url).status_code,401)
        reference=dict(problem=123,total=1,origin="external",local_replay_verified=False,
                       prize_eligibility_verified=False,entries=[{"path":"proofs/Erdos123.lean"}])
        with patch("external_proof_index.lookup",return_value=reference) as lookup:
            response=self.client.get(url,headers=headers)
            self.assertEqual(response.status_code,200)
            lookup.assert_called_once_with(123,limit=10)
            result=response.json["external_research"]
            self.assertEqual(result["status"],"available")
            self.assertFalse(result["local_replay_verified"])
            self.assertFalse(result["prize_eligibility_verified"])
        with patch("external_proof_index.lookup",side_effect=OSError("missing index")):
            response=self.client.get(url,headers=headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json["external_research"]["status"],"unavailable")
