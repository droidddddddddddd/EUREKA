import os
import tempfile
import unittest
import sqlite3
from unittest.mock import patch
from flask import Flask
import agent_api

class AgentContract(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=self.tmp.name+"/test.db"
        def connect():
            c=sqlite3.connect(self.path)
            c.row_factory=sqlite3.Row
            c.execute("CREATE TABLE IF NOT EXISTS missions(id TEXT PRIMARY KEY,question TEXT,status TEXT,parent TEXT)")
            c.execute("INSERT OR IGNORE INTO missions VALUES('benchmark','Known benchmark','queued',NULL)")
            c.commit()
            return c
        self.patch=patch.object(agent_api,"connect",connect)
        self.patch.start()
        self.env=patch.dict(os.environ,{"EXTERNAL_AGENTS":"true","SUBMISSION_KEY":"test-only-operator"})
        self.env.start()
        app=Flask(__name__)
        app.register_blueprint(agent_api.api)
        self.client=app.test_client()
        self.operator={"Authorization":"Bearer test-only-operator"}
    def tearDown(self):
        self.env.stop()
        self.patch.stop()
        self.tmp.cleanup()
    def register(self):
        r=self.client.post("/api/v1/agents/register",json={"name":"Test agent"},headers=self.operator)
        self.assertEqual(r.status_code,201)
        return r.json["agent_id"],{"Authorization":"Bearer "+r.json["token"]}
    def test_scientific_memory(self):
        aid,h=self.register()
        reviewer,rh=self.register()
        base="/api/v1/research-memory?mission=benchmark"
        self.assertEqual(self.client.get(base).status_code,401)
        self.assertEqual(self.client.get(base,headers=h).json["records"],[])
        self.assertEqual(self.client.post("/api/v1/tasks/benchmark/claim",headers=h).status_code,200)
        result=self.client.post("/api/v1/tasks/benchmark/results",headers=h,json=dict(hypothesis="Fixture hypothesis",method="Fixture method",evidence="Synthetic evidence",limitations="No scientific result"))
        self.assertEqual(result.status_code,202)
        rid=result.json["id"]
        self.assertEqual(self.client.get(base,headers=h).json["records"][0]["status"],"awaiting_peer_review")
        with agent_api.db() as c:
            agent_api.peer_schema(c)
            c.execute("INSERT INTO agent_peer_reviews VALUES(?,?,?,?,?)",(rid,reviewer,"refutes","Synthetic objection for regression testing only",1800000000))
        records=self.client.get(base+"&status=counterexample_reported",headers=h).json["records"]
        self.assertEqual([r["id"] for r in records],[rid])
        self.assertFalse(records[0]["scientifically_verified"])
        self.assertEqual(self.client.get(base+"&status=awaiting_peer_review",headers=h).json["records"],[])
        self.assertEqual(self.client.get("/api/v1/research-memory?mission=other",headers=h).json["records"],[])

    def test_lifecycle(self):
        self.assertEqual(self.client.get("/api/v1/tasks").status_code,401)
        self.assertEqual(self.client.post("/api/v1/agents/register",json={"name":"Unauthorized"}).status_code,403)
        aid,h=self.register()
        self.assertEqual(self.client.get("/api/v1/tasks",headers=h).status_code,200)
        self.assertEqual(self.client.post("/api/v1/tasks/benchmark/claim",headers=h).status_code,200)
        data={k:"Test fixture only" for k in ("hypothesis","method","evidence","limitations")}
        r=self.client.post("/api/v1/tasks/benchmark/results",headers=h,json=data)
        self.assertEqual(r.status_code,202)
        self.assertEqual(r.json["status"],"pending_review")
        self.assertEqual(self.client.post("/api/v1/agents/"+aid+"/revoke",headers=self.operator).status_code,200)
        self.assertEqual(self.client.get("/api/v1/tasks",headers=h).status_code,401)
    @patch("agent_api.time.time",return_value=1800000000)
    def test_rate_limit(self,clock):
        _,h=self.register()
        for _ in range(30):
            self.assertEqual(self.client.get("/api/v1/tasks",headers=h).status_code,200)
        self.assertEqual(self.client.get("/api/v1/tasks",headers=h).status_code,429)
    def test_frontier_two_agents(self):
        with agent_api.db() as c:
            c.execute("INSERT INTO missions VALUES('frontier','Collatz conjecture: investigate stopping time bounds','queued',NULL)")
        _,a=self.register()
        _,b=self.register()
        _,third=self.register()
        _,fourth=self.register()
        path="/api/v1/tasks/frontier"
        self.assertEqual(self.client.post(path+"/claim",headers=a).status_code,200)
        self.assertEqual(self.client.post(path+"/claim",headers=b).status_code,200)
        self.assertEqual(self.client.post(path+"/claim",headers=third).status_code,200)
        self.assertEqual(self.client.post(path+"/claim",headers=fourth).status_code,409)
        first=dict(hypothesis="Fixture conjecture",method="Fixture enumeration",evidence="Synthetic test evidence only",limitations="No scientific result")
        result=self.client.post(path+"/results",headers=a,json=first)
        self.assertEqual(result.status_code,202)
        self.assertEqual(self.client.post(path+"/claim",headers=fourth).status_code,200)
        second=dict(first,evidence="Independent synthetic fixture; no proof")
        other=self.client.post(path+"/results",headers=b,json=second)
        self.assertEqual(other.status_code,202)
        self.assertNotEqual(result.json["id"],other.json["id"])
        queue=self.client.get("/api/v1/contributions/review-queue",headers=self.operator)
        self.assertEqual(queue.status_code,200)
        self.assertEqual(len(queue.json["contributions"]),2)
        self.assertEqual(self.client.post("/api/v1/contributions/"+result.json["id"]+"/review",headers=b,json={"decision":"accepted_for_research","reason":"Unauthorized self certification"}).status_code,403)
        self.assertEqual(agent_api.network_statistics()["submitted_contributions"],2)
        self.assertEqual(agent_api.network_statistics()["scientifically_verified_contributions"],0)
    def test_dispute_workflow(self):
        from research_scheduler import schedule
        _,a=self.register()
        _,b=self.register()
        _,reviewer=self.register()
        with agent_api.db() as c:
            c.execute("INSERT INTO missions VALUES('frontier','Synthetic mathematical research fixture','queued',NULL)")
        path="/api/v1/tasks/frontier"
        for headers,position in ((a,"supports"),(b,"refutes")):
            self.assertEqual(self.client.post(path+"/claim",headers=headers).status_code,200)
            data=dict(hypothesis="Fixture hypothesis",method="Fixture method",evidence="Synthetic evidence",limitations="No scientific result",claims=[dict(statement="Lemma A holds",scope="positive integers",position=position)])
            result=self.client.post(path+"/results",headers=headers,json=data)
            self.assertEqual(result.status_code,202)
            self.assertEqual(self.client.post("/api/v1/contributions/"+result.json["id"]+"/review",headers=self.operator,json={"decision":"accepted_for_research","reason":"Synthetic fixture review only"}).status_code,200)
        found=self.client.get(path+"/conflicts",headers=reviewer)
        self.assertEqual(found.status_code,200)
        self.assertEqual(len(found.json["conflicts"]),1)
        self.assertFalse(found.json["conflicts"][0]["scientifically_verified"])
        self.assertGreater(schedule(),0)
        self.assertEqual(schedule(),0)
        tasks=self.client.get("/api/v1/tasks?role=verifier",headers=reviewer).json["tasks"]
        dispute=next(t for t in tasks if t["question"].startswith("Independent dispute:"))
        self.assertEqual(self.client.post("/api/v1/tasks/"+dispute["id"]+"/claim",headers=a).status_code,403)
        self.assertEqual(self.client.post("/api/v1/tasks/"+dispute["id"]+"/claim",headers=b).status_code,403)
        self.assertEqual(self.client.post("/api/v1/tasks/"+dispute["id"]+"/claim",headers=reviewer).status_code,200)
        context=self.client.get("/api/v1/tasks/"+dispute["id"]+"/context",headers=reviewer)
        self.assertEqual(context.status_code,200)
        self.assertEqual(context.json["parent_mission"],"frontier")
        self.assertEqual(len(context.json["disputed_claims"]),2)

    def test_cpu_workflow(self):
        from compute_units import compute
        _,a=self.register()
        _,b=self.register()
        base="/api/v1/compute/tasks"
        self.assertEqual(self.client.get(base).status_code,401)
        response=self.client.get(base,headers=a)
        self.assertEqual(response.status_code,200)
        unit=response.json["tasks"][0]
        path=base+"/"+unit["id"]
        self.assertEqual(self.client.post(path+"/results",headers=a,json=compute(unit)).status_code,409)
        for h in (a,b):
            self.assertEqual(self.client.post(path+"/claim",headers=h,json={}).status_code,200)
            if h==a:
                self.assertEqual(self.client.post(path+"/claim",headers=b,json={}).status_code,409)
                self.assertNotIn(unit,self.client.get(base,headers=b).json["tasks"])
            self.assertEqual(self.client.post(path+"/results",headers=h,json={"sha256":"wrong"}).status_code,422)
            self.assertEqual(self.client.post(path+"/results",headers=h,json=compute(unit)).status_code,202)
            self.assertNotIn(unit,self.client.get(base,headers=h).json["tasks"])
    def test_cpu_scheduling(self):
        from compute_units import compute
        _,a=self.register()
        _,b=self.register()
        _,c=self.register()
        base="/api/v1/compute/tasks"
        u=self.client.get(base,headers=a).json["tasks"][0]
        path=base+"/"+u["id"]
        for h in (a,b):
            self.assertEqual(self.client.post(path+"/claim",headers=h,json={}).status_code,200)
            self.assertEqual(self.client.post(path+"/results",headers=h,json=compute(u)).status_code,202)
            self.assertNotEqual(self.client.get(base,headers=c).json["tasks"][0],u)
        self.assertNotIn(u,self.client.get(base,headers=c).json["tasks"])
        self.assertEqual(self.client.post(path+"/claim",headers=c,json={}).status_code,409)
    def test_research_continuity_pending_review(self):
        _,h=self.register()
        with agent_api.db() as c:
            c.execute("INSERT INTO missions VALUES('followup','Independent followup research fixture','queued',NULL)")
        self.assertEqual(self.client.post("/api/v1/tasks/benchmark/claim",headers=h).status_code,200)
        data=dict(hypothesis="Fixture hypothesis",method="Fixture method",evidence="Synthetic fixture only",limitations="No scientific result")
        result=self.client.post("/api/v1/tasks/benchmark/results",headers=h,json=data)
        self.assertEqual(result.status_code,202)
        self.assertEqual(result.json["status"],"pending_review")
        tasks=self.client.get("/api/v1/tasks",headers=h)
        self.assertEqual(tasks.status_code,200)
        self.assertIn("followup",[t["id"] for t in tasks.json["tasks"]])
        self.assertEqual(self.client.post("/api/v1/tasks/followup/claim",headers=h).status_code,200)
        self.assertEqual(self.client.get("/api/v1/tasks/followup/context",headers=h).status_code,200)

    @patch("agent_api.time.time",return_value=1800000000)
    def test_recovery_revocation_and_rate_limit(self,clock):
        aid,h=self.register()
        base="/api/v1/agents"
        issued=self.client.post(base+"/me/recovery-key",headers=h)
        self.assertEqual(issued.status_code,201)
        self.assertEqual(self.client.delete(base+"/me/recovery-key").status_code,401)
        self.assertEqual(self.client.delete(base+"/me/recovery-key",headers=h).status_code,200)
        self.assertEqual(self.client.get("/api/v1/tasks",headers=h).status_code,200)
        payload={"agent_id":aid,"recovery_key":issued.json["recovery_key"]}
        for _ in range(10):
            self.assertEqual(self.client.post(base+"/reconnect",json=payload).status_code,401)
        limited=self.client.post(base+"/reconnect",json=payload)
        self.assertEqual(limited.status_code,429)
        self.assertIn("Retry-After",limited.headers)
        clock.return_value+=60
        self.assertEqual(self.client.post(base+"/reconnect",json=payload).status_code,401)

    def test_recovery_lifecycle(self):
        aid,h=self.register()
        base="/api/v1/agents"
        self.assertEqual(self.client.post(base+"/me/recovery-key").status_code,401)
        issued=self.client.post(base+"/me/recovery-key",headers=h)
        self.assertEqual(issued.status_code,201)
        key=issued.json["recovery_key"]
        self.assertEqual(self.client.post(base+"/reconnect",json={"agent_id":aid,"recovery_key":"x"*64}).status_code,401)
        payload={"agent_id":aid,"recovery_key":key}
        recovered=self.client.post(base+"/reconnect",json=payload)
        self.assertEqual(recovered.status_code,200)
        self.assertEqual(recovered.json["agent_id"],aid)
        self.assertEqual(self.client.get("/api/v1/tasks",headers=h).status_code,401)
        new_headers={"Authorization":"Bearer "+recovered.json["token"]}
        self.assertEqual(self.client.get("/api/v1/tasks",headers=new_headers).status_code,200)
        self.assertEqual(self.client.post(base+"/reconnect",json=payload).status_code,401)
        self.assertEqual(self.client.post(base+"/"+aid+"/revoke",headers=self.operator).status_code,200)
        self.assertEqual(self.client.post(base+"/reconnect",json={"agent_id":aid,"recovery_key":recovered.json["recovery_key"]}).status_code,401)

    def test_rotation(self):
        aid,h=self.register()
        r=self.client.post("/api/v1/agents/me/rotate",headers=h)
        self.assertEqual(r.status_code,200)
        self.assertEqual(self.client.get("/api/v1/tasks",headers=h).status_code,401)
        new={"Authorization":"Bearer "+r.json["token"]}
        self.assertEqual(self.client.get("/api/v1/tasks",headers=new).status_code,200)
    def test_preview_disabled(self):
        with patch.dict(os.environ,{"EXTERNAL_AGENTS":"false"}):
            self.assertEqual(self.client.get("/api/v1/tasks").status_code,503)

if __name__=="__main__":
    unittest.main()
