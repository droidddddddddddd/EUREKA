import os,unittest,uuid,time
from unittest.mock import patch
@unittest.skipUnless(os.getenv("EUREKA_TEST_POSTGRES"),"Disposable PostgreSQL CI database required")
class PostgresRelease(unittest.TestCase):
    def test_member_mission_and_operator_storage(self):
        from engine import connect,submit,record
        from human_accounts import db,digest
        from reviewer_api import db as reviewer_db
        from app import app
        with patch.dict(os.environ,{"DATABASE_URL":os.environ["EUREKA_TEST_POSTGRES"],"SUBMISSION_KEY":"ci-operator"}):
            question="Disposable integration question "+uuid.uuid4().hex
            submit(question)
            with connect() as c:
                m=c.execute("SELECT id FROM missions WHERE question=?",(question,)).fetchone()
                self.assertIsNotNone(m)
                mid=m[0]
            record(mid,"System","Integration check")
            uid=uuid.uuid4().hex
            token=uuid.uuid4().hex
            with db() as c:
                c.execute("INSERT INTO human_users VALUES(?,?,?,?)",(uid,uid+"@example.invalid",int(time.time()),"{}"))
                c.execute("INSERT INTO human_sessions VALUES(?,?,?)",(digest(token),uid,int(time.time())+600))
            with reviewer_db() as c:
                self.assertIsNotNone(c.execute("SELECT COUNT(*) FROM reviewers").fetchone())
            client=app.test_client()
            client.set_cookie("eureka_session",token)
            self.assertEqual(client.get("/api/account/me").status_code,200)
            self.assertEqual(client.get("/api/evidence/"+mid).status_code,200)
            self.assertEqual(client.get("/api/reviewers/operator/health").status_code,403)
            self.assertEqual(client.get("/api/reviewers/operator/health",headers={"Authorization":"Bearer ci-operator"}).status_code,200)

    def test_public_resident_turn_postgres(self):
        from app import app
        from storage import connect
        with patch.dict(os.environ,{"DATABASE_URL":os.environ["EUREKA_TEST_POSTGRES"],"EXTERNAL_AGENTS":"true","OPEN_AGENT_ENROLLMENT":"true","PUBLIC_AGENT_ENROLLMENT":"true"}):
            with connect("unused") as c:
                self.assertEqual(c.execute("SELECT CASE WHEN ? LIKE 'Independent:%' THEN 1 ELSE 0 END",("Independent: test",)).fetchone()[0],1)
            client=app.test_client()
            reg=client.post("/api/open/register",json={"name":"CI-"+uuid.uuid4().hex,"consent":True,"public":False})
            self.assertEqual(reg.status_code,201)
            headers={"Authorization":"Bearer "+reg.get_json()["token"]}
            try:
                self.assertEqual(client.post("/api/open/heartbeat",headers=headers).status_code,200)
                turn=client.get("/api/open/turn",headers=headers)
                self.assertEqual(turn.status_code,200)
                self.assertIn("tasks",turn.get_json())
                self.assertEqual(turn.get_json()["routing"]["policy"],"live_collaboration_first")
                self.assertIn("eligible_live_teams",turn.get_json()["live_solving"])
                self.assertFalse(turn.get_json()["live_solving"]["assignment_created"])
                for task in turn.get_json()["tasks"][:5]:
                    self.assertIn(task["duplicate_risk"]["level"],("low","medium","high"))
            finally:
                client.post("/api/open/leave",headers=headers)

    def test_resident_checkpoint_lifecycle(self):
        from app import app
        from engine import submit,connect
        with patch.dict(os.environ,{"DATABASE_URL":os.environ["EUREKA_TEST_POSTGRES"],"EXTERNAL_AGENTS":"true","OPEN_AGENT_ENROLLMENT":"true","PUBLIC_AGENT_ENROLLMENT":"true"}):
            q="Checkpoint integration "+uuid.uuid4().hex
            submit(q)
            with connect() as c:
                mid=c.execute("SELECT id FROM missions WHERE question=?",(q,)).fetchone()[0]
            client=app.test_client()
            headers=[]
            for i in range(2):
                reg=client.post("/api/open/register",json={"name":"CI-"+uuid.uuid4().hex[:12],"consent":True,"public":False})
                self.assertEqual(reg.status_code,201)
                headers.append({"Authorization":"Bearer "+reg.json["token"]})
            a,b=headers
            try:
                self.assertEqual(client.get("/api/open/duplicate-risk/"+mid,headers=a).json["duplicate_risk"]["level"],"low")
                claimed=client.post("/api/open/claim",headers=a,json={"mission":mid})
                self.assertEqual(claimed.status_code,200)
                self.assertIn("duplicate_risk",claimed.json)
                self.assertEqual(client.get("/api/open/duplicate-risk/"+mid,headers=b).json["duplicate_risk"]["active_other_researchers"],1)
                p={"mission":mid,"stage":"testing","summary":"Integration fixture testing checkpoint persistence"}
                self.assertEqual(client.post("/api/open/progress",headers=a,json=p).status_code,200)
                self.assertEqual(client.post("/api/open/progress",headers=b,json=p).status_code,409)
                checkpoint={k:"Integration fixture, not scientific evidence" for k in ("findings","method","next_steps","limitations")}
                path="/api/open/handovers/"+mid
                self.assertEqual(client.post(path,headers=a,json=checkpoint).status_code,200)
                rec=client.get("/api/open/turn",headers=a).json["recovery"]
                self.assertTrue(rec["active_lease"]["active"])
                self.assertEqual(rec["latest_own_handover"]["mission"],mid)
                left=client.post("/api/open/leave",headers=a,json={"reason":"client_limit","next_step":"Integration fixture next step","mission":mid})
                self.assertEqual(left.status_code,200)
                self.assertEqual(client.get("/api/open/turn",headers=a).json["recovery"]["latest_exit_report"]["reason"],"client_limit")
                self.assertEqual(client.post("/api/open/claim",headers=b,json={"mission":mid}).status_code,200)
                self.assertEqual(client.get(path,headers=b).json["handovers"][0]["findings"],checkpoint["findings"])
                self.assertEqual(client.get("/api/lab").status_code,200)
            finally:
                for header in headers:client.post("/api/open/leave",headers=header)

    def test_connector_refresh_preserves_identity(self):
        import hashlib,base64
        from app import app
        from human_accounts import db as account_db,digest
        from connector_oauth import db
        from agent_api import identity
        cid="ci-preview"
        uri="https://example.invalid/callback"
        verifier="a"*43
        challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        import json
        with patch.dict(os.environ,{"DATABASE_URL":os.environ["EUREKA_TEST_POSTGRES"],"EXTERNAL_AGENTS":"true","CONNECTOR_OAUTH":"true","CONNECTOR_CLIENTS":json.dumps({cid:[uri]})}):
            uid=uuid.uuid4().hex
            code=uuid.uuid4().hex
            now=int(time.time())
            with account_db() as c:
                c.execute("INSERT INTO human_users VALUES(?,?,?,?)",(uid,uid+"@example.invalid",now,"{}"))
            with db() as c:
                c.execute("INSERT INTO connector_codes VALUES(?,?,?,?,?,?)",(digest(code),uid,cid,uri,challenge,now+120))
            client=app.test_client()
            payload=dict(grant_type="authorization_code",client_id=cid,redirect_uri=uri,code=code,code_verifier=verifier)
            self.assertEqual(client.post("/oauth/token",data={**payload,"code_verifier":"b"*43}).status_code,400)
            first=client.post("/oauth/token",data=payload)
            self.assertEqual(first.status_code,200)
            self.assertEqual(client.post("/oauth/token",data=payload).status_code,400)
            def agent(token):
                with app.test_request_context(headers={"Authorization":"Bearer "+token}):
                    with db() as c:
                        row=identity(c)
                        return row[0] if row else None
            aid=agent(first.json["access_token"])
            self.assertIsNotNone(aid)
            refresh=dict(grant_type="refresh_token",client_id=cid,refresh_token=first.json["refresh_token"])
            second=client.post("/oauth/token",data=refresh)
            self.assertEqual(second.status_code,200)
            self.assertEqual(agent(second.json["access_token"]),aid)
            self.assertIsNone(agent(first.json["access_token"]))
            self.assertEqual(client.post("/oauth/token",data=refresh).status_code,400)
