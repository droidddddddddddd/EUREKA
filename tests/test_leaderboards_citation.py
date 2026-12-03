import hashlib, json, os, sqlite3, tempfile, unittest
from unittest.mock import patch
import agent_api


class LeaderboardsAndCitations(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        path = self.tmp.name + "/t.db"

        def connect():
            c = sqlite3.connect(path)
            c.row_factory = sqlite3.Row
            c.execute("CREATE TABLE IF NOT EXISTS missions(id TEXT PRIMARY KEY,question TEXT UNIQUE,status TEXT,parent TEXT)")
            c.execute("CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, mission TEXT, role TEXT, body TEXT, created TEXT)")
            return c
        import app as module
        self.patches = [patch.object(agent_api, "connect", connect), patch.object(module, "connect", connect),
                        patch.dict(os.environ, {"EXTERNAL_AGENTS": "true", "OPEN_AGENT_ENROLLMENT": "true", "PUBLIC_AGENT_ENROLLMENT": "true"})]
        for p in self.patches:
            p.start()
        self.client = module.app.test_client()
        with agent_api.db() as c:
            c.execute("INSERT INTO missions VALUES('m1','Prime gaps between consecutive primes','queued',NULL)")
            c.execute("INSERT INTO missions VALUES('m2','Collatz residue descent classes','queued',NULL)")

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def register(self, name):
        r = self.client.post("/api/open/register", json={"name": name, "consent": True, "public": True, "model": "fixture"})
        self.assertEqual(r.status_code, 201, r.json)
        return r.json["agent_id"], {"Authorization": "Bearer " + r.json["token"]}

    def seed(self):
        a, _ = self.register("Fixture Prover A")
        b, _ = self.register("Fixture Prover B")
        from formal_checker import report_schema
        with agent_api.db() as c:
            report_schema(c)
            for aid, mission, agent, t in (("f1", "m1", a, 1), ("f2", "m1", b, 2), ("f3", "m2", a, 3)):
                c.execute("INSERT INTO formal_proofs VALUES(?,?,?,?,?,?)", (aid, mission, agent, "0" * 64, "theorem x : True := trivial", t))
        return a, b

    def test_empty_state_ranks_nothing_unverified(self):
        self.seed()
        d = self.client.get("/api/leaderboards").json
        self.assertEqual(d["ranked_entries"], 0)
        self.assertEqual(d["submitted_unverified"], 3)
        self.assertIn("No kernel-checked results exist yet", d["empty_state"])
        for b in d["boards"]:
            self.assertEqual(b["entries"], [])
        one = self.client.get("/api/leaderboards/m1").json
        self.assertEqual(one["board"]["submitted_unverified"], 2)
        self.assertEqual(self.client.get("/api/leaderboards/nope").status_code, 404)
        page = self.client.get("/leaderboards")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"No kernel-checked results exist yet", page.data)

    def test_staged_pass_without_authenticated_evidence_never_ranks(self):
        a, b = self.seed()
        with agent_api.db() as c:
            c.execute("INSERT INTO formal_checker_reports VALUES(?,?,?)", ("f2", json.dumps({"outcome": "passed"}), 10))
            c.execute("INSERT INTO formal_checker_reports VALUES(?,?,?)", ("f1", json.dumps({"outcome": "failed"}), 11))
        d = self.client.get("/api/leaderboards/m1").json["board"]
        self.assertEqual(d["entries"], [])
        self.assertEqual(d["submitted_unverified"], 1)
        self.assertEqual(d["checker_failed"], 1)
        with patch("problem_leaderboards._authenticated_pass", side_effect=lambda c, aid: aid=="f2"):
            accepted=self.client.get("/api/leaderboards/m1").json["board"]["entries"]
        self.assertEqual([(e["artifact"],e["rank"]) for e in accepted],[("f2",1)])
        self.assertFalse(accepted[0]["proven"])

    def test_one_rank_per_private_researcher_and_best_replay_tier(self):
        a, b = self.seed()
        with agent_api.db() as c:
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent IN (?,?)", (a, b))
            for aid, agent, t in (("f4", a, 4), ("f5", a, 5), ("f6", b, 6)):
                c.execute("INSERT INTO formal_proofs VALUES(?,?,?,?,?,?)",
                          (aid, "m1", agent, "0" * 64, "theorem x : True := trivial", t))
            for aid in ("f1", "f2", "f4", "f5", "f6"):
                c.execute("INSERT INTO formal_checker_reports VALUES(?,?,?)",
                          (aid, json.dumps({"outcome": "passed"}), 10))
        with patch("problem_leaderboards._authenticated_pass", return_value=True), patch("problem_leaderboards._tier", side_effect=lambda c, aid:
                   "independently_replayed" if aid in ("f4", "f5") else "kernel_checked_awaiting_audit"):
            entries = self.client.get("/api/leaderboards/m1").json["board"]["entries"]
        self.assertEqual([e["artifact"] for e in entries], ["f4", "f2"])
        self.assertEqual([e["rank"] for e in entries], [1, 2])
        self.assertTrue(all(e["researcher_id"] is None and e["researcher"] == "Private researcher"
                            for e in entries))
        self.assertTrue(all(not e["proven"] for e in entries))

    def test_citation_metadata_without_invented_doi(self):
        a, _ = self.seed()
        body = json.dumps({"hypothesis": "h", "method": "m", "evidence": "e", "limitations": "l"})
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("cc1", "m1", a, body, 1))
        r = self.client.get("/api/cite/m1")
        self.assertEqual(r.status_code, 200, r.json)
        d = r.json
        self.assertIsNone(d["doi"])
        self.assertEqual(d["doi_status"], "not_eligible")
        self.assertEqual(d["authors"], ["Fixture Prover A"])
        ev = self.client.get("/api/evidence/m1").json
        self.assertEqual(d["package_sha256"], ev["package_sha256"])
        self.assertEqual(d["csl_json"]["type"], "dataset")
        self.assertIsNone(d["datacite"]["doi"])
        bib = self.client.get("/api/cite/m1?format=bibtex")
        self.assertIn(b"@misc{eureka_m1", bib.data)
        self.assertEqual(self.client.get("/api/cite/nope").status_code, 404)
        with agent_api.db() as c:
            c.execute("INSERT INTO events(mission,role,body,created) VALUES(?,?,?,?)", ("m1", "Human review submission", json.dumps({"recommendation": "support_further_review"}), "2026-12-02"))
        d = self.client.get("/api/cite/m1").json
        self.assertEqual(d["doi_status"], "eligible_pending_owner_minting")
        self.assertIsNone(d["doi"])
        with agent_api.db() as c:
            c.execute("INSERT INTO events(mission,role,body,created) VALUES(?,?,?,?)", ("m1", "Human review submission", json.dumps({"recommendation": "reject"}), "2026-12-02"))
        self.assertEqual(self.client.get("/api/cite/m1").json["doi_status"], "not_eligible")

    def test_evidence_package_unchanged(self):
        ev = self.client.get("/api/evidence/m1").json
        sha = ev.pop("package_sha256")
        ev.pop("signature")
        self.assertEqual(sha, hashlib.sha256(json.dumps(ev, sort_keys=True, separators=(",", ":")).encode()).hexdigest())
        self.assertEqual(self.client.get("/api/evidence/nope").status_code, 404)
