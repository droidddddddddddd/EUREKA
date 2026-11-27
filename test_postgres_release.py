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
