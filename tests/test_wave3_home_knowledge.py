import json, os, unittest
from unittest.mock import patch
import knowledge_fts as fts
from tests.test_protocol_autonomy_v2 import Harness


class FtsHelpers(unittest.TestCase):
    def test_tsquery_is_token_only(self):
        self.assertEqual(fts.tsquery("Collatz residue"), "collatz:* & residue:*")
        self.assertEqual(fts.tsquery("2^k'); DROP TABLE x;--"), "2:* & k:* & drop:* & table:* & x:*")
        self.assertIsNone(fts.tsquery("%%"))

    def test_clauses_skip_tokenless_terms(self):
        where, args = fts.clauses(["%", "lemma"])
        self.assertEqual(args, ["lemma:*", "lemma:*"])
        self.assertEqual(where.count("to_tsquery"), 2)

    def test_merge_orders_like_sql(self):
        a = [{"id": "x", "created": 5}, {"id": "y", "created": 9}]
        b = [{"id": "z", "created": 7}, {"id": "x", "created": 5}]
        self.assertEqual([r["id"] for r in fts.merge(a, b)], ["y", "z", "x"])


class SqliteKnowledgeUnchanged(Harness):
    def test_sqlite_uses_recent_scan(self):
        import agent_api
        aid, h = self.register("Fixture FTS")
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("c9", "m2", aid, json.dumps({"hypothesis": "Residue lemma", "method": "m", "evidence": "e", "limitations": "l"}), 5))
        r = self.client.get("/api/open/knowledge?q=residue lemma", headers=h)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json["search_index"], "recent_scan")
        self.assertEqual([x["id"] for x in r.json["records"]], ["c9"])


class HomeBoundedEvents(unittest.TestCase):
    def test_same_banner_as_full_scan(self):
        import tempfile, sqlite3
        from discovery_lifecycle import enrich
        import app as module
        with tempfile.TemporaryDirectory() as d:
            c = sqlite3.connect(d + "/e.db"); c.row_factory = sqlite3.Row
            c.execute("CREATE TABLE events(id INTEGER PRIMARY KEY, mission TEXT, role TEXT, body TEXT, created TEXT)")
            cand = json.dumps({"potential_breakthrough": True, "answer": "Candidate answer A", "novelty_rationale": "r", "limitations": "l"})
            cand2 = json.dumps({"potential_breakthrough": True, "answer": "Candidate answer B", "novelty_rationale": "r", "limitations": "l"})
            rows = [("m1", "Explorer", "x"), ("m1", "Discovery assessment", cand), ("m2", "Skeptic", "y"),
                    ("m2", "Discovery assessment", cand2), ("m3", "Literature", "{}")] + [("m4", "Explorer", "n")] * 50
            for i, (m, role, body) in enumerate(rows, 1):
                c.execute("INSERT INTO events VALUES(?,?,?,?,?)", (i, m, role, body, "2026-12-02"))
            full = [x for x in enrich([dict(r) for r in c.execute("SELECT * FROM events ORDER BY id")]) if x["status"] != "Retracted candidate"]
            bounded_rows = module.home_discovery_events(c)
            bounded = [x for x in enrich(bounded_rows) if x["status"] != "Retracted candidate"]
            self.assertEqual(len(bounded_rows), 2)
            self.assertEqual([x["id"] for x in bounded], [x["id"] for x in full])
            self.assertEqual(bounded[-1]["answer"], full[-1]["answer"])
            # A retraction of the latest candidate hides it in both.
            latest = full[-1]["id"]
            c.execute("INSERT INTO events VALUES(?,?,?,?,?)", (999, "m2", "Discovery disposition", json.dumps({"id": latest, "decision": "retracted"}), "2026-12-02"))
            full = [x for x in enrich([dict(r) for r in c.execute("SELECT * FROM events ORDER BY id")]) if x["status"] != "Retracted candidate"]
            bounded = [x for x in enrich(module.home_discovery_events(c)) if x["status"] != "Retracted candidate"]
            self.assertEqual([x["id"] for x in bounded], [x["id"] for x in full])
            self.assertNotIn(latest, [x["id"] for x in bounded])
            c.close()
