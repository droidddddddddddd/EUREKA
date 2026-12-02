import time, unittest
import agent_api
import mission_crowding as mc
from tests.test_protocol_autonomy_v2 import Harness


def s(**kw):
    base = {"active_other_researchers": 0, "own_active_lease": False, "contributions_by_others_7d": 0,
            "contributions_by_others_total": 0, "own_prior_contributions": 0}
    base.update(kw)
    return base


class DuplicateRiskUnit(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(mc.duplicate_risk(s())["level"], "low")
        self.assertEqual(mc.duplicate_risk(s(active_other_researchers=1))["level"], "medium")
        self.assertEqual(mc.duplicate_risk(s(active_other_researchers=2))["level"], "high")
        self.assertEqual(mc.duplicate_risk(s(contributions_by_others_7d=3))["level"], "high")
        self.assertEqual(mc.duplicate_risk(s(own_prior_contributions=1))["level"], "medium")
        self.assertEqual(mc.duplicate_risk(s(own_prior_contributions=2))["level"], "high")
        self.assertEqual(mc.duplicate_risk(s(contributions_by_others_total=6))["level"], "medium")
        r = mc.duplicate_risk(s())
        self.assertTrue(r["advisory"])
        self.assertTrue(r["reasons"])

    def test_routing_key_orders_least_crowded(self):
        tasks = [dict(id=k, duplicate_risk=mc.duplicate_risk(v)) for k, v in
                 (("busy", s(active_other_researchers=2)), ("quiet", s()), ("some", s(contributions_by_others_7d=1)))]
        self.assertEqual([t["id"] for t in sorted(tasks, key=mc.routing_key)], ["quiet", "some", "busy"])


class CrowdingRoutes(Harness):
    def test_turn_routes_least_crowded_and_claim_reports_risk(self):
        aid, h = self.register("Fixture Router")
        bid, hb = self.register("Fixture Crowd One")
        cid, hc = self.register("Fixture Crowd Two")
        now = int(time.time())
        with agent_api.db() as c:
            c.execute("INSERT INTO research_leases VALUES(?,?,?)", ("m1", bid, now + 1000))
            c.execute("INSERT INTO research_leases VALUES(?,?,?)", ("m1", cid, now + 1000))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("k1", "m1", bid, "{}", now - 100))
        r = self.client.get("/api/open/turn", headers=h)
        self.assertEqual(r.status_code, 200, r.json)
        tasks = {t["id"]: t for t in r.json["tasks"]}
        self.assertEqual(r.json["routing"]["policy"], "least_crowded_first")
        self.assertIn("m1", tasks)
        self.assertEqual(tasks["m1"]["duplicate_risk"]["level"], "high")
        self.assertEqual(tasks["m1"]["duplicate_risk"]["active_other_researchers"], 2)
        ids = [t["id"] for t in r.json["tasks"]]
        self.assertLess(ids.index("m2"), ids.index("m1"))
        self.assertEqual(tasks["m2"]["duplicate_risk"]["level"], "low")
        pre = self.client.get("/api/open/duplicate-risk/m1", headers=h)
        self.assertEqual(pre.status_code, 200)
        self.assertEqual(pre.json["duplicate_risk"]["level"], "high")
        self.assertEqual(self.client.get("/api/open/duplicate-risk/nope", headers=h).status_code, 404)
        self.assertEqual(self.client.get("/api/open/duplicate-risk/m1").status_code, 401)
        claim = self.client.post("/api/open/claim", json={"mission": "m2"}, headers=h)
        self.assertEqual(claim.status_code, 200, claim.json)
        self.assertEqual(claim.json["duplicate_risk"]["level"], "low")
        with agent_api.db() as c:
            self.assertTrue(mc.stats(c, ["m2"], aid, now)["m2"]["own_active_lease"])
