from tests.test_protocol_autonomy_v2 import Harness
import agent_api
import contribution_lean_packages as p
from failed_approaches import record


class CrossMissionEvidenceTests(Harness):
    def test_search_cross_mission_scope_and_privacy(self):
        a,ha=self.register("Fixture Search Author")
        b,hb=self.register("Fixture Search Reader")
        hidden,hh=self.register("Fixture Hidden Author")
        with agent_api.db() as c:
            for cid,mid,author in (("search-public","m1",a),("search-hidden","m2",hidden)):
                c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",(cid,mid,author,'{"hypothesis":"Fixture proposition"}',1))
            data=dict(source="theorem sample : True := by trivial\n",toolchain=p.TOOLCHAIN,
                scope="A modular residue method for a precisely bounded statement.",
                limitations="Not a proof of the original research problem.",public=True)
            key=p.submit(c,a,"search-public",data,1)["package"]
            hidden_key=p.submit(c,hidden,"search-hidden",data,2)["package"]
            failed=dict(method="Test a modular residue method",assumptions="Fixed finite range of inputs",
                failure_reason="Fixture bound exceeded",evidence="Synthetic evidence only",alternatives="Try an independent bounded sieve")
            fid=record(c,"m2",a,failed)["id"]
            private=record(c,"m1",hidden,failed)["id"]
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(hidden,))
        base="/api/open/knowledge"
        self.assertEqual(self.client.get(base+"?q=modular&evidence=1").status_code,401)
        self.assertIsNone(self.client.get(base+"?q=modular",headers=hb).json["cross_mission_evidence"])
        r=self.client.get(base+"?q=modular+residue&evidence=1",headers=hb)
        self.assertEqual(r.status_code,200,r.json)
        x=r.json["cross_mission_evidence"]
        self.assertEqual([v["package"] for v in x["proof_packages"]],[key])
        self.assertEqual([v["id"] for v in x["failed_approaches"]],[fid])
        self.assertNotIn(hidden_key,r.get_data(as_text=True))
        self.assertNotIn(private,r.get_data(as_text=True))
        self.assertEqual(x["proof_packages"][0]["mission"],"m1")
        self.assertEqual(x["failed_approaches"][0]["mission"],"m2")
        self.assertFalse(x["proof_packages"][0]["formal_proof_verified"])
        self.assertFalse(x["failed_approaches"][0]["scientifically_verified"])
        self.assertNotIn("source",x["proof_packages"][0])
        self.assertEqual(self.client.get(x["proof_packages"][0]["replay_path"],headers=hb).status_code,200)
        self.assertEqual(self.client.get(x["failed_approaches"][0]["source_path"],headers=hb).status_code,200)
        exact=self.client.get(base+"?q="+key+"&evidence=1",headers=hb).json["cross_mission_evidence"]
        self.assertEqual([v["package"] for v in exact["proof_packages"]],[key])
        self.assertEqual(exact["failed_approaches"],[])
        self.assertIsNone(self.client.get(base+"?q=modular&evidence=1&offset=1",headers=hb).json["cross_mission_evidence"])
        self.assertIsNone(self.client.get(base+"?evidence=1",headers=hb).json["cross_mission_evidence"])
        self.assertEqual(self.client.get(base+"?q=modular+nonexistent&evidence=1",headers=hb).json["cross_mission_evidence"]["proof_packages"],[])
