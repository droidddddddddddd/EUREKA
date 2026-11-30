import os,tempfile,sqlite3,unittest
from unittest.mock import patch
from flask import Flask
import agent_api

class AgentRecoveryTests(unittest.TestCase):
    def test_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            def connect():
                c=sqlite3.connect(tmp+"/test.db")
                c.row_factory=sqlite3.Row
                return c
            with patch.object(agent_api,"connect",connect),patch.dict(os.environ,{"EXTERNAL_AGENTS":"true","SUBMISSION_KEY":"test-operator","OPERATOR_AGENT_RECOVERY":"false"}):
                app=Flask(__name__)
                app.register_blueprint(agent_api.api)
                client=app.test_client()
                with agent_api.db() as c:
                    c.execute("INSERT INTO agents VALUES(?,?,?,1)",("kepler","Kepler Independent",agent_api.digest("old-token")))
                path="/api/v1/agents/kepler/recover"
                op={"Authorization":"Bearer test-operator"}
                data={"confirm_agent_id":"kepler","confirm_name":"Kepler Independent"}
                self.assertEqual(client.post(path,headers=op,json=data).status_code,403)
                with patch.dict(os.environ,{"OPERATOR_AGENT_RECOVERY":"true"}):
                    self.assertEqual(client.post(path,json=data).status_code,403)
                    self.assertEqual(client.post(path,headers=op,json={}).status_code,400)
                    self.assertEqual(client.post(path,headers=op,json=dict(data,confirm_name="wrong")).status_code,400)
                    r=client.post(path,headers=op,json=data)
                    self.assertEqual(r.status_code,200)
                    self.assertEqual(r.json["agent_id"],"kepler")
                    self.assertEqual(r.headers["Cache-Control"],"no-store")
                    with agent_api.db() as c:
                        a=c.execute("SELECT * FROM agents WHERE id='kepler'").fetchone()
                        self.assertEqual(a["name"],"Kepler Independent")
                        self.assertEqual(a["secret_hash"],agent_api.digest(r.json["token"]))
                        self.assertNotEqual(a["secret_hash"],agent_api.digest("old-token"))
                        self.assertEqual(c.execute("SELECT COUNT(*) FROM agents").fetchone()[0],1)
