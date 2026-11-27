import unittest,tempfile,os
from unittest.mock import patch
import engine
from app import app
class HumanAccountTests(unittest.TestCase):
    def test_email_flow(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(engine,"DB",os.path.join(tmp,"test.db")),patch.dict(os.environ,{"HUMAN_ACCOUNTS":"true","SMTP_HOST":"test","SMTP_FROM":"test@example.com","SMTP_USERNAME":"test","SMTP_PASSWORD":"test"}),patch("human_accounts.send_code") as mail:
            c=app.test_client()
            email="member@example.com"
            self.assertEqual(c.post("/api/account/code",json={"email":email}).status_code,200)
            code=mail.call_args.args[1]
            self.assertEqual(c.post("/api/account/verify",json={"email":email,"code":"wrong"}).status_code,401)
            self.assertEqual(c.post("/api/account/verify",json={"email":email,"code":code}).status_code,200)
            self.assertEqual(c.get("/api/account/me").get_json()["email"],email)
            self.assertEqual(c.post("/api/account/verify",json={"email":email,"code":code}).status_code,401)
            self.assertEqual(c.post("/api/account/preferences",json={"discovery_email":True,"socials":{"x":"example"}}).status_code,200)
            self.assertTrue(c.get("/api/account/me").get_json()["preferences"]["discovery_email"])
            self.assertEqual(c.post("/api/account/delete",json={"confirm":"DELETE"}).status_code,200)
            self.assertEqual(c.get("/api/account/me").status_code,401)
