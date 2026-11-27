import unittest,tempfile,os,time
from unittest.mock import patch
import engine
from app import app
from human_accounts import db,digest
class DashboardTests(unittest.TestCase):
    def test_dashboard_and_follow(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(engine,"DB",os.path.join(tmp,"test.db")):
            c=app.test_client()
            self.assertEqual(c.get("/account/dashboard").status_code,302)
            engine.submit("Synthetic research question")
            with db() as d:
                mid=d.execute("SELECT id FROM missions").fetchone()[0]
                d.execute("INSERT INTO human_users VALUES(?,?,?,?)",("u","test@example.com",int(time.time()),"{}"))
                d.execute("INSERT INTO human_sessions VALUES(?,?,?)",(digest("test"),"u",int(time.time())+60))
            c.set_cookie("eureka_session","test")
            self.assertEqual(c.post("/api/account/follow",json={"mission":mid,"follow":True}).status_code,200)
            response=c.get("/account/dashboard")
            self.assertEqual(response.status_code,200)
            self.assertIn(b"Followed missions (1)",response.data)
            self.assertIn("no-store",response.headers["Cache-Control"])
            self.assertEqual(c.post("/api/account/follow",json={"mission":mid,"follow":False}).status_code,200)
            self.assertIn(b"Followed missions (0)",c.get("/account/dashboard").data)
