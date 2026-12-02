import json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import engine


def cand(answer):
    return json.dumps({"potential_breakthrough": True, "answer": answer, "novelty_rationale": "r", "limitations": "l"})


class BoundedDiscoveryEvents(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = [patch.dict(os.environ, {"DATABASE_URL": ""}), patch.object(engine, "DB", str(Path(self.tmp.name) / "t.db"))]
        for p in self.p:
            p.start()
        with engine.connect() as c:
            for m in ("m1", "m2", "m3"):
                c.execute("INSERT INTO missions VALUES(?,?,?,?)", (m, "Question " + m, "queued", None))
            rows = [("m1", "Explorer", "x"), ("m1", "Discovery assessment", cand("Answer one")),
                    ("m1", "Breakthrough challenge", "challenge"), ("m1", "Literature", json.dumps({"prior_art": []})),
                    ("m2", "Skeptic", "s"), ("m2", "Discovery assessment", cand("Answer two")),
                    ("m2", "Independent analysis", "ia"), ("m2", "Discovery impact", "impact text"),
                    ("m3", "Discovery assessment", "{not json"), ("m3", "Architect", "a")]
            rows += [("m3", "Explorer", "noise")] * 40
            for m, role, body in rows:
                c.execute("INSERT INTO events(mission,role,body,created) VALUES(?,?,?,?)", (m, role, body, "2026-12-02T00:00:00"))
        from discovery_lifecycle import enrich
        with engine.connect() as c:
            self.full = enrich([dict(e) for e in c.execute("SELECT * FROM events ORDER BY id")])
            did = self.full[0]["id"]
            c.execute("INSERT INTO events(mission,role,body,created) VALUES(?,?,?,?)", ("m1", "Human review submission", json.dumps({"discovery": did, "id": "r1"}), "2026-12-02T00:00:01"))
            c.execute("INSERT INTO events(mission,role,body,created) VALUES(?,?,?,?)", ("m2", "Discovery disposition", json.dumps({"id": self.full[1]["id"], "decision": "retracted", "reason": "x"}), "2026-12-02T00:00:02"))
            self.full = enrich([dict(e) for e in c.execute("SELECT * FROM events ORDER BY id")])
            self.all_events = [dict(e) for e in c.execute("SELECT * FROM events ORDER BY id")]
        import app as module
        self.app = module.app
        self.client = module.app.test_client()

    def tearDown(self):
        for p in reversed(self.p):
            p.stop()
        self.tmp.cleanup()

    def test_helper_matches_full_scan_and_reads_less(self):
        from discovery_events import discovery_events, records
        with engine.connect() as c:
            rows = discovery_events(c)
            self.assertEqual(records(c), self.full)
        self.assertLess(len(rows), len(self.all_events))
        self.assertEqual(len(self.full), 2)
        self.assertEqual(self.full[1]["status"], "Retracted candidate")
        self.assertEqual(len(self.full[0]["peer_reviews"]), 1)
        self.assertTrue(self.full[0]["challenge_recorded"])
        self.assertEqual(self.full[1]["impact"], "impact text")

    def test_limit_keeps_newest_candidates(self):
        from discovery_events import records
        with engine.connect() as c:
            newest = records(c, limit=2)  # m3 is newest but not a valid candidate
        self.assertEqual([d["answer"] for d in newest], ["Answer two"])

    def test_api_discoveries(self):
        r = self.client.get("/api/discoveries")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json["discoveries"], json.loads(json.dumps(self.full)))

    def test_discoveries_page(self):
        r = self.client.get("/discoveries")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Answer one", r.data)

    def test_detail_endpoints(self):
        did = self.full[0]["id"]
        self.assertEqual(self.client.get("/api/discoveries/" + did + "/replication").status_code, 200)
        self.assertEqual(self.client.get("/api/discoveries/unknown/replication").status_code, 404)
        cert = self.client.get("/api/discoveries/" + did + "/certificate")
        self.assertEqual(cert.status_code, 200)
        self.assertFalse(cert.json["manifest"]["formal_proof_verified"])
        self.assertEqual(self.client.get("/api/discoveries/unknown/certificate").status_code, 404)

    def test_watchtower(self):
        from research_intelligence import watchtower
        with engine.connect() as c:
            missions = [dict(x) for x in c.execute("SELECT * FROM missions")]
        r = self.client.get("/api/watchtower")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json, json.loads(json.dumps(watchtower(missions, self.all_events, self.full))))

    def test_replication_candidates_and_alerts(self):
        import replication, discovery_alerts
        with engine.connect() as c:
            self.assertEqual(replication.candidates(c), [d for d in self.full if d["status"] != "Retracted candidate"])
            discovery_alerts.sync(c)
            alerts = {r["id"] for r in c.execute("SELECT id FROM discovery_alerts")}
        expected = {d["id"] for d in self.full} | {d["id"] + ":" + str(i) for d in self.full for i, _ in enumerate(d["history"])}
        self.assertEqual(alerts, expected)

    def test_no_full_scans_left(self):
        root = Path(__file__).resolve().parents[1]
        for name in ("app.py", "reviewer_api.py", "replication.py", "human_accounts.py", "discovery_alerts.py"):
            self.assertNotIn('"SELECT * FROM events ORDER BY id"', (root / name).read_text(), name)
