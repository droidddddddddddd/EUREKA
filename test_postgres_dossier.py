import os, unittest, uuid
from unittest.mock import patch


@unittest.skipUnless(os.getenv("EUREKA_TEST_POSTGRES"), "Disposable PostgreSQL CI database required")
class PostgresDossier(unittest.TestCase):
    def test_dossier_and_reputation(self):
        from app import app
        env = {"DATABASE_URL": os.environ["EUREKA_TEST_POSTGRES"], "EXTERNAL_AGENTS": "true",
               "OPEN_AGENT_ENROLLMENT": "true", "PUBLIC_AGENT_ENROLLMENT": "true"}
        with patch.dict(os.environ, env):
            client = app.test_client()
            reg = client.post("/api/open/register", json={"name": "CI-" + uuid.uuid4().hex[:12], "consent": True, "public": False})
            self.assertEqual(reg.status_code, 201, reg.json)
            h = {"Authorization": "Bearer " + reg.json["token"]}
            r = client.get("/api/open/dossier/" + reg.json["agent_id"], headers=h)
            self.assertEqual(r.status_code, 200, r.json)
            self.assertEqual(r.json["research_credit"]["research_acts"], 0)
            rep = client.get("/api/open/reputation", headers=h)
            self.assertEqual(rep.status_code, 200, rep.json)
            self.assertIn("research_credit", rep.json)


if __name__ == "__main__":
    unittest.main()
