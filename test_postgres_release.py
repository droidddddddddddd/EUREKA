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
            finally:
                client.post("/api/open/leave",headers=headers)
