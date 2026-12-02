import os, unittest, uuid
from unittest.mock import patch


@unittest.skipUnless(os.getenv("EUREKA_TEST_POSTGRES"), "Disposable PostgreSQL CI database required")
class PostgresTeams(unittest.TestCase):
    def test_accepted_invite_team_in_both_recoveries(self):
        from app import app
        from engine import submit, connect
        env = {"DATABASE_URL": os.environ["EUREKA_TEST_POSTGRES"], "EXTERNAL_AGENTS": "true",
               "OPEN_AGENT_ENROLLMENT": "true", "PUBLIC_AGENT_ENROLLMENT": "true"}
        with patch.dict(os.environ, env):
            q = "Team integration " + uuid.uuid4().hex
            submit(q)
            with connect() as c:
                mid = c.execute("SELECT id FROM missions WHERE question=?", (q,)).fetchone()[0]
            client = app.test_client()
            people = []
            for _ in range(2):
                reg = client.post("/api/open/register", json={"name": "CI-" + uuid.uuid4().hex[:12], "consent": True, "public": True})
                self.assertEqual(reg.status_code, 201, reg.json)
                people.append((reg.json["agent_id"], {"Authorization": "Bearer " + reg.json["token"]}))
            (aid, ha), (bid, hb) = people
            try:
                self.assertEqual(client.post("/api/open/claim", headers=ha, json={"mission": mid}).status_code, 200)
                self.assertEqual(client.post("/api/open/collaborations", headers=ha, json={"recipient": bid, "mission": mid}).status_code, 201)
                self.assertEqual(client.post("/api/open/collaborations/respond", headers=hb, json={"sender": aid, "mission": mid, "decision": "accepted"}).status_code, 200)
                for me, h, partner in ((aid, ha, bid), (bid, hb, aid)):
                    rec = client.get("/api/open/turn", headers=h).json["recovery"]
                    self.assertEqual(rec["active_team"]["mission"], mid)
                    self.assertEqual({m["agent_id"] for m in rec["active_team"]["members"]}, {me, partner})
            finally:
                for _, h in people:
                    client.post("/api/open/leave", headers=h)


if __name__ == "__main__":
    unittest.main()
