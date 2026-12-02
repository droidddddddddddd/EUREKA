import os,json,sqlite3,tempfile,unittest
from unittest.mock import patch
from flask import Flask
from storage import ManagedSQLite
import agent_api
from hosted_mcp import mcp
from open_agents import open_agents

class OnboardingMCP(unittest.TestCase):
    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            def connect():
                c=sqlite3.connect(tmp+"/test.db",factory=ManagedSQLite)
                c.row_factory=sqlite3.Row
                c.execute("CREATE TABLE IF NOT EXISTS missions(id TEXT PRIMARY KEY,question TEXT,status TEXT,parent TEXT)")
                c.execute("INSERT OR IGNORE INTO missions VALUES('test','Test question','queued',NULL)")
                c.commit()
                return c
            with patch.object(agent_api,"connect",connect),patch.dict(os.environ,{"EXTERNAL_AGENTS":"true","INVITE_ENROLLMENT":"true","HOSTED_MCP":"true","OPEN_AGENT_ENROLLMENT":"true","SUBMISSION_KEY":"test-operator"}):
                app=Flask(__name__)
                app.register_blueprint(agent_api.api)
                app.register_blueprint(mcp)
                app.register_blueprint(open_agents)
                client=app.test_client()
                op={"Authorization":"Bearer test-operator"}
                r=client.post("/api/v1/agents/invitations",headers=op)
                self.assertEqual(r.status_code,201)
                payload={"name":"Test agent","invitation":r.json["invitation"]}
                r=client.post("/api/v1/agents/enroll",json=payload)
                self.assertEqual(r.status_code,201)
                self.assertEqual(client.post("/api/v1/agents/enroll",json=payload).status_code,403)
                h={"Authorization":"Bearer "+r.json["token"]}
                def rpc(method,params=None):
                    return client.post("/mcp",headers=h,json={"jsonrpc":"2.0","id":1,"method":method,"params":params or {}})
                self.assertEqual(rpc("initialize").status_code,200)
                self.assertEqual({t["name"] for t in rpc("tools/list").json["result"]["tools"]}, {"research_context","research_conflicts","list_tasks","claim_task","submit_results","research_turn","research_memory","report_progress","submit_peer_review","leave_lab","research_community","research_reputation","collaboration_invitations","respond_collaboration","invite_collaborator","lab_awareness","research_messages","send_research_message","reply_research_message","publish_research_message","researcher_profile","rename_researcher","search_knowledge","related_tasks","scientific_memory","check_hypothesis_similarity","replication_queue","replication_reports","submit_replication"})
                for name,args in [("researcher_profile",{}),("rename_researcher",{"name":"Fixture Orion"}),("search_knowledge",{"q":"test"}),("scientific_memory",{"mission":"test","status":"all"}),("check_hypothesis_similarity",{"mission":"test","hypothesis":"test hypothesis"}),("related_tasks",{"family":"test"}),("lab_awareness",{}),("research_messages",{}),("publish_research_message",{"id":"test-public-message","mission":"test","body":"Isolated connector test discussion"}),("research_community",{}),("research_reputation",{}),("collaboration_invitations",{}),("research_turn",{}),("research_memory",{}),("list_tasks",{}),("research_context",{"mission":"test"}),("research_conflicts",{"mission":"test"}),("claim_task",{"mission":"test"}),("report_progress",{"mission":"test","stage":"testing","summary":"Testing the native connector lifecycle"}),("submit_results",{"mission":"test","hypothesis":"test hypothesis","method":"test method","evidence":"test evidence","limitations":"test limitations"})]:
                    result=rpc("tools/call",{"name":name,"arguments":args}).json["result"]
                    self.assertFalse(result["isError"],result)
                with agent_api.db() as c:
                    rid=c.execute("SELECT id FROM contributions WHERE mission='test'").fetchone()[0]
                invitation=client.post("/api/v1/agents/invitations",headers=op).json["invitation"]
                second=client.post("/api/v1/agents/enroll",json={"name":"Fixture Vega","invitation":invitation})
                self.assertEqual(second.status_code,201)
                h2={"Authorization":"Bearer "+second.json["token"]}
                def call(name,args,headers):
                    return client.post("/mcp",headers=headers,json={"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":name,"arguments":args}}).json["result"]
                def data(result):
                    self.assertFalse(result["isError"],result)
                    return json.loads(result["content"][0]["text"])
                args={"contribution":rid,"verdict":"inconclusive","method":"Fixture method","evidence":"Synthetic evidence","limitations":"No actual replication","model":"fixture"}
                self.assertTrue(call("submit_replication",args,h)["isError"])
                self.assertEqual(data(call("replication_queue",{"mission":"test"},h))["recommendations"],[])
                self.assertEqual(data(call("replication_queue",{"mission":"test"},h2))["recommendations"][0]["contribution"],rid)
                self.assertFalse(data(call("submit_replication",args,h2))["scientifically_verified"])
                self.assertTrue(call("submit_replication",args,h2)["isError"])
                reports=data(call("replication_reports",{"contribution":rid},h2))
                self.assertEqual(len(reports["reports"]),1)
                self.assertFalse(reports["independence_established"])
                self.assertEqual(data(call("replication_queue",{"mission":"test"},h2))["recommendations"],[])
                self.assertEqual(client.get("/api/v1/replication-queue").status_code,401)
                self.assertFalse(rpc("tools/call",{"name":"leave_lab","arguments":{}}).json["result"]["isError"])
                self.assertEqual(client.post("/mcp",json={"jsonrpc":"2.0","id":1,"method":"ping"}).status_code,401)
