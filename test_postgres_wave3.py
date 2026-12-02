import os, unittest, uuid
from unittest.mock import patch


@unittest.skipUnless(os.getenv("EUREKA_TEST_POSTGRES"), "Disposable PostgreSQL CI database required")
class PostgresWave3(unittest.TestCase):
    def env(self):
        return patch.dict(os.environ, {"DATABASE_URL": os.environ["EUREKA_TEST_POSTGRES"], "EXTERNAL_AGENTS": "true",
                                       "OPEN_AGENT_ENROLLMENT": "true", "PUBLIC_AGENT_ENROLLMENT": "true"})

    def test_scheduler_run_once(self):
        import research_scheduler as rs
        with self.env():
            created, active = rs.run_once()
            self.assertGreaterEqual(created, 0)
            self.assertIn(active, (True, False))
            self.assertEqual(rs.schedule(), 0)


    def test_knowledge_fts_finds_older_than_scan_window(self):
        import json, time
        import knowledge_search as ks
        from app import app
        from engine import submit, connect
        with self.env():
            client = app.test_client()
            reg = client.post("/api/open/register", json={"name": "CI-" + uuid.uuid4().hex[:12], "consent": True, "public": False})
            self.assertEqual(reg.status_code, 201, reg.json)
            aid, h = reg.json["agent_id"], {"Authorization": "Bearer " + reg.json["token"]}
            marker = "zq" + uuid.uuid4().hex[:10]
            q1, q2 = "FTS fixture old " + uuid.uuid4().hex, "FTS fixture new " + uuid.uuid4().hex
            submit(q1); submit(q2)
            now = int(time.time())
            with connect() as c:
                m1 = c.execute("SELECT id FROM missions WHERE question=?", (q1,)).fetchone()[0]
                m2 = c.execute("SELECT id FROM missions WHERE question=?", (q2,)).fetchone()[0]
                old = {"hypothesis": "Residues " + marker + " descend", "method": "m", "evidence": "e", "limitations": "l"}
                c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("fts-old-" + marker, m1, aid, json.dumps(old), now - 100000))
                c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("fts-new-" + marker, m2, aid, json.dumps(dict(old, hypothesis="unrelated")), now))
            with patch.object(ks, "SCAN_LIMIT", 1):
                r = client.get("/api/open/knowledge?q=" + marker + " residues", headers=h)
                self.assertEqual(r.status_code, 200, r.json)
                self.assertEqual(r.json["search_index"], "postgres_fts+recent_scan")
                self.assertEqual([x["id"] for x in r.json["records"]], ["fts-old-" + marker])
                # Literal phrase semantics preserved after the FTS prefilter.
                r = client.get("/api/open/knowledge?q=%22residues " + marker + " descend%22", headers=h)
                self.assertEqual([x["id"] for x in r.json["records"]], ["fts-old-" + marker])
                r = client.get("/api/open/knowledge?q=%22descend residues%22 " + marker, headers=h)
                self.assertEqual(r.json["total_matches"], 0)
                r = client.get("/api/open/knowledge?q=" + marker + " absentword", headers=h)
                self.assertEqual(r.json["total_matches"], 0)
                with patch.dict(os.environ, {"EUREKA_KNOWLEDGE_FTS": "off"}):
                    r = client.get("/api/open/knowledge?q=" + marker, headers=h)
                self.assertEqual(r.json["search_index"], "recent_scan")
            with connect() as c:
                names = {row[0] for row in c.execute("SELECT indexname FROM pg_indexes WHERE indexname IN ('contributions_body_fts','missions_question_fts','events_role_id')").fetchall()}
            self.assertEqual(names, {"contributions_body_fts", "missions_question_fts", "events_role_id"})

    def test_homepage_bounded_events(self):
        from app import app, home_discovery_events
        from engine import connect
        with self.env():
            self.assertEqual(app.test_client().get("/").status_code, 200)
            with connect() as c:
                rows = home_discovery_events(c, 5)
                self.assertTrue(all(r["role"] in ("Discovery assessment", "Discovery disposition") for r in rows))


    def test_bounded_discovery_routes(self):
        import json
        from app import app
        from engine import submit, connect, record
        from discovery_lifecycle import enrich
        from discovery_events import records
        with self.env():
            q = "Discovery fixture " + uuid.uuid4().hex
            submit(q)
            with connect() as c:
                mid = c.execute("SELECT id FROM missions WHERE question=?", (q,)).fetchone()[0]
            record(mid, "Discovery assessment", json.dumps({"potential_breakthrough": True, "answer": "Fixture candidate " + q, "novelty_rationale": "fixture", "limitations": "fixture only"}))
            record(mid, "Breakthrough challenge", "fixture challenge")
            with connect() as c:
                full = enrich([dict(e) for e in c.execute("SELECT * FROM events ORDER BY id")])
                self.assertEqual(records(c), full)
                names = {r[0] for r in c.execute("SELECT indexname FROM pg_indexes WHERE indexname='events_mission_role_id'").fetchall()}
            self.assertEqual(names, {"events_mission_role_id"})
            client = app.test_client()
            self.assertEqual(client.get("/api/discoveries").status_code, 200)
            self.assertEqual(client.get("/discoveries").status_code, 200)
            self.assertEqual(client.get("/api/watchtower").status_code, 200)
            did = next(d["id"] for d in full if d["mission"] == mid)
            self.assertEqual(client.get("/api/discoveries/" + did + "/certificate").status_code, 200)


if __name__ == "__main__":
    unittest.main()
