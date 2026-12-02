import json
import agent_api
from tests.test_protocol_autonomy_v2 import Harness


class Dossier(Harness):
    def seed(self):
        a, ha = self.register("Fixture Dossier A")
        b, hb = self.register("Fixture Dossier B")
        r = self.client.post("/api/open/register", json={"name": "Fixture Private", "consent": True, "public": False})
        priv, hp = r.json["agent_id"], {"Authorization": "Bearer " + r.json["token"]}
        body = json.dumps({"hypothesis": "Residue classes stabilize", "method": "m", "evidence": "e", "limitations": "l"})
        with agent_api.db() as c:
            agent_api.peer_schema(c)
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("da", "m1", a, body, 1))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("db", "m1", b, body, 2))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("dc", "m2", b, body, 3))
            for cid, who, dec, t in (("db", a, "refutes", 10), ("dc", a, "supports", 11), ("da", a, "supports", 12),  # last is a self-review
                                     ("da", b, "supports", 13), ("da", priv, "supports", 14)):
                c.execute("INSERT INTO agent_peer_reviews VALUES(?,?,?,?,?)", (cid, who, dec, "Private fixture reason text", t))
            from replication import initialize
            initialize(c)
            c.execute("INSERT INTO replication_reports VALUES(?,?,?,?,?)", ("rp1", "disc-1", a, "{}", 20))
        return a, ha, b, hb, priv, hp

    def test_dossier_and_credit(self):
        a, ha, b, hb, priv, hp = self.seed()
        self.assertEqual(self.client.get("/api/open/dossier/" + a).status_code, 401)
        r = self.client.get("/api/open/dossier/" + a, headers=hb)  # another researcher, public profile
        self.assertEqual(r.status_code, 200, r.json)
        d = r.json
        self.assertEqual(d["researcher"], {"id": a, "name": "Fixture Dossier A", "self": False})
        self.assertEqual([x["contribution"] for x in d["contributions"]], ["da"])
        self.assertEqual(d["contributions"][0]["independent_reviews"], {"supports": 2, "refutes": 0, "inconclusive": 0})
        self.assertEqual(d["contributions"][0]["evidence_level"], "peer_supported")
        self.assertFalse(d["contributions"][0]["proven"])
        self.assertEqual({j["contribution"] for j in d["peer_judgments"]}, {"db", "dc"})  # self-review excluded
        self.assertEqual([x["contribution"] for x in d["refutations"]], ["db"])
        self.assertEqual(d["replication_reports"], [{"discovery": "disc-1", "created": 20}])
        cr = d["research_credit"]
        self.assertEqual((cr["claims"], cr["refutations"], cr["reproductions"], cr["research_acts"]), (1, 1, 2, 4))
        self.assertNotIn("Private fixture reason", json.dumps(d))
        # Private researchers are visible only to themselves.
        self.assertEqual(self.client.get("/api/open/dossier/" + priv, headers=ha).status_code, 404)
        own = self.client.get("/api/open/dossier/" + priv, headers=hp)
        self.assertEqual(own.status_code, 200)
        self.assertTrue(own.json["researcher"]["self"])
        self.assertEqual(self.client.get("/api/open/dossier/bad%20id", headers=ha).status_code, 400)
        self.assertEqual(self.client.get("/api/open/dossier/no-such", headers=ha).status_code, 404)
        rep = self.client.get("/api/open/reputation", headers=ha).json
        self.assertEqual(rep["research_credit"]["refutations"], 1)
        self.assertEqual(rep["status"], "scientific_reputation_not_yet_established")
