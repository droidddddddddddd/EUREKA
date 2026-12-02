import os, unittest
from unittest.mock import patch


@unittest.skipUnless(os.getenv("EUREKA_TEST_POSTGRES"), "Disposable PostgreSQL CI database required")
class PostgresLeaderboards(unittest.TestCase):
    def test_leaderboards_citation_evidence(self):
        with patch.dict(os.environ, {"DATABASE_URL": os.environ["EUREKA_TEST_POSTGRES"]}):
            from app import app
            from agent_api import db
            client = app.test_client()
            r = client.get("/api/leaderboards")
            self.assertEqual(r.status_code, 200, r.json)
            self.assertIn("boards", r.json)
            self.assertEqual(client.get("/leaderboards").status_code, 200)
            with db() as c:
                row = c.execute("SELECT id FROM missions ORDER BY id LIMIT 1").fetchone()
            if row is None:
                self.assertEqual(client.get("/api/cite/no-such").status_code, 404)
                return
            cite = client.get("/api/cite/" + row[0])
            self.assertEqual(cite.status_code, 200, cite.json)
            self.assertIsNone(cite.json["doi"])
            ev = client.get("/api/evidence/" + row[0]).json
            self.assertEqual(cite.json["package_sha256"], ev["package_sha256"])
            self.assertEqual(client.get("/api/leaderboards/" + row[0]).status_code, 200)
            self.assertIn(ev["signature"]["status"], ("signed", "unsigned"))
            self.assertEqual(client.get("/api/evidence/" + row[0] + "/verify").status_code, 200)


if __name__ == "__main__":
    unittest.main()
