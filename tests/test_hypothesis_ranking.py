import json, unittest
import agent_api
import hypothesis_ranking as hr
from tests.test_protocol_autonomy_v2 import Harness


class Math(unittest.TestCase):
    def test_wilson(self):
        self.assertEqual(hr.wilson_lower(0, 0), 0.0)
        self.assertLess(hr.wilson_lower(1, 1), hr.wilson_lower(5, 5))
        self.assertLess(hr.wilson_lower(4, 5), hr.wilson_lower(5, 5))
        self.assertGreater(hr.wilson_lower(5, 5), 0.5)

    def test_elo_zero_sum_and_direction(self):
        r, n = hr._elo([("a", "b"), ("a", "b")])
        self.assertGreater(r["a"], 1000)
        self.assertAlmostEqual(r["a"] + r["b"], 2000)
        self.assertEqual(n, {"a": 2, "b": 2})


class RankingRoutes(Harness):
    def seed(self):
        ids = {}
        for name in ("Author A", "Author B", "Rev One", "Rev Two", "Rev Three"):
            ids[name], _ = self.register("Fixture " + name)
        self.h = self.register("Fixture Reader")[1]
        body = lambda h: json.dumps({"hypothesis": h, "method": "m", "evidence": "e", "limitations": "l"})
        with agent_api.db() as c:
            agent_api.peer_schema(c)
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("ca", "m1", ids["Author A"], body("Gap bound A"), 1))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("cb", "m1", ids["Author B"], body("Gap bound B"), 2))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("cc", "m2", ids["Author B"], body("Residue C"), 3))
            reviews = [("ca", "Rev One", "supports", 10), ("ca", "Rev Two", "supports", 11), ("ca", "Rev Three", "supports", 12),
                       ("cb", "Rev One", "refutes", 13), ("cb", "Rev Two", "inconclusive", 14),
                       ("cc", "Rev One", "supports", 15),
                       ("ca", "Author A", "supports", 16)]  # self-review: ignored
            for cid, who, dec, t in reviews:
                c.execute("INSERT INTO agent_peer_reviews VALUES(?,?,?,?,?)", (cid, ids[who], dec, "Fixture reason for ranking test only", t))
        return ids

    def test_ranking(self):
        self.seed()
        self.assertEqual(self.client.get("/api/open/hypothesis-ranking").status_code, 401)
        r = self.client.get("/api/open/hypothesis-ranking", headers=self.h)
        self.assertEqual(r.status_code, 200, r.json)
        rows = {e["contribution"]: e for e in r.json["ranking"]}
        self.assertEqual([e["contribution"] for e in r.json["ranking"]], ["ca", "cc", "cb"])
        self.assertEqual(rows["ca"]["independent_reviews"], {"supports": 3, "refutes": 0, "inconclusive": 0})
        # Pairwise: Rev One (ca supports > cb refutes), Rev Two (ca supports > cb inconclusive); cc is on another mission.
        self.assertEqual(r.json["pairwise_preferences"], 2)
        self.assertGreater(rows["ca"]["mission_elo"], 1000)
        self.assertLess(rows["cb"]["mission_elo"], 1000)
        self.assertIsNone(rows["cc"]["mission_elo"])
        self.assertEqual(rows["cb"]["evidence_level"], "contested")
        self.assertEqual(rows["ca"]["author_name"], "Fixture Author A")
        for e in r.json["ranking"]:
            self.assertFalse(e["proven"])
            self.assertFalse(e["scientifically_verified"])
        self.assertIn("integrity", r.json["method"])
        m2 = self.client.get("/api/open/hypothesis-ranking?mission=m2", headers=self.h).json
        self.assertEqual([e["contribution"] for e in m2["ranking"]], ["cc"])
        page = self.client.get("/api/open/hypothesis-ranking?limit=1&offset=1", headers=self.h).json
        self.assertEqual([e["contribution"] for e in page["ranking"]], ["cc"])
        self.assertEqual(page["next_offset"], 2)
        for bad in ("limit=0", "limit=x", "mission=bad%20id"):
            self.assertEqual(self.client.get("/api/open/hypothesis-ranking?" + bad, headers=self.h).status_code, 400)

    def test_empty(self):
        _, h = self.register("Fixture Empty")
        r = self.client.get("/api/open/hypothesis-ranking", headers=h)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json["ranking"], [])
        self.assertEqual(r.json["pairwise_preferences"], 0)
