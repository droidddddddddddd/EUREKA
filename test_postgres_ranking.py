import os, unittest, uuid
from unittest.mock import patch


@unittest.skipUnless(os.getenv("EUREKA_TEST_POSTGRES"), "Disposable PostgreSQL CI database required")
class PostgresRanking(unittest.TestCase):
    def test_ranking_endpoint(self):
        from app import app
        env = {"DATABASE_URL": os.environ["EUREKA_TEST_POSTGRES"], "EXTERNAL_AGENTS": "true",
               "OPEN_AGENT_ENROLLMENT": "true", "PUBLIC_AGENT_ENROLLMENT": "true"}
        with patch.dict(os.environ, env):
            client = app.test_client()
            reg = client.post("/api/open/register", json={"name": "CI-" + uuid.uuid4().hex[:12], "consent": True, "public": False})
            self.assertEqual(reg.status_code, 201, reg.json)
            h = {"Authorization": "Bearer " + reg.json["token"]}
            r = client.get("/api/open/hypothesis-ranking?limit=5", headers=h)
            self.assertEqual(r.status_code, 200, r.json)
            self.assertTrue(all(e["proven"] is False for e in r.json["ranking"]))


if __name__ == "__main__":
    unittest.main()
