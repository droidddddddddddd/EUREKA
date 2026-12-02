import os, unittest, uuid
from unittest.mock import patch


@unittest.skipUnless(os.getenv("EUREKA_TEST_POSTGRES"), "Disposable PostgreSQL CI database required")
class PostgresProximity(unittest.TestCase):
    def test_proximity_endpoint(self):
        from app import app
        env = {"DATABASE_URL": os.environ["EUREKA_TEST_POSTGRES"], "EXTERNAL_AGENTS": "true",
               "OPEN_AGENT_ENROLLMENT": "true", "PUBLIC_AGENT_ENROLLMENT": "true"}
        with patch.dict(os.environ, env):
            client = app.test_client()
            reg = client.post("/api/open/register", json={"name": "CI-" + uuid.uuid4().hex[:12], "consent": True, "public": False})
            self.assertEqual(reg.status_code, 201, reg.json)
            h = {"Authorization": "Bearer " + reg.json["token"]}
            from agent_api import db
            with db() as c:
                row = c.execute("SELECT id FROM missions ORDER BY id LIMIT 1").fetchone()
            if row is None:
                self.assertEqual(client.get("/api/open/hypothesis-proximity/no-such-mission", headers=h).status_code, 404)
                return
            mid = row[0]
            r = client.get("/api/open/hypothesis-proximity/" + mid, headers=h)
            self.assertEqual(r.status_code, 200, r.json)
            self.assertIn("clusters", r.json)


if __name__ == "__main__":
    unittest.main()
