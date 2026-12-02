import json
import agent_api
from tests.test_protocol_autonomy_v2 import Harness

BASE = "the residue of the Collatz map modulo powers of two stabilizes after a bounded number of steps for odd seeds"


class Proximity(Harness):
    def test_graph(self):
        a, h = self.register("Fixture Prox A")
        b, _ = self.register("Fixture Prox B")
        d, _ = self.register("Fixture Prox D")
        body = lambda hyp: json.dumps({"hypothesis": hyp, "method": "exhaustive search up to 2^20", "evidence": "tables", "limitations": "l"})
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("p1", "m1", a, body(BASE), 1))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("p2", "m1", b, body(BASE + " and grows linearly"), 2))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("p3", "m1", d, body("prime gaps between consecutive primes satisfy a Cramer type bound on average"), 3))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("p4", "m2", a, body(BASE), 4))
        self.assertEqual(self.client.get("/api/open/hypothesis-proximity/m1").status_code, 401)
        r = self.client.get("/api/open/hypothesis-proximity/m1", headers=h)
        self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual(r.json["examined"], 3)  # p4 is on another mission
        self.assertEqual([(e["a"], e["b"]) for e in r.json["edges"]], [("p2", "p1")])
        self.assertTrue(r.json["edges"][0]["near_duplicate"])
        self.assertEqual(r.json["clusters"], [{"id": 0, "members": ["p1", "p2"]}])
        nodes = {n["contribution"]: n for n in r.json["nodes"]}
        self.assertIsNone(nodes["p3"]["cluster"])
        self.assertEqual(nodes["p1"]["author_name"], "Fixture Prox A")
        self.assertIn("Not a judgment", r.json["notice"])
        strict = self.client.get("/api/open/hypothesis-proximity/m1?threshold=0.95", headers=h).json
        self.assertEqual(strict["edges"], [])
        for bad in ("m1?threshold=0.1", "m1?threshold=x", "bad%20id"):
            self.assertEqual(self.client.get("/api/open/hypothesis-proximity/" + bad, headers=h).status_code, 400)
        self.assertEqual(self.client.get("/api/open/hypothesis-proximity/nope", headers=h).status_code, 404)
