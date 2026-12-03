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


    def test_transfer_hints_use_evidence_metadata_not_title_alone(self):
        a,ha=self.register("Fixture Transfer Author")
        b,hb=self.register("Fixture Transfer Reader")
        hidden,hh=self.register("Fixture Transfer Hidden")
        with agent_api.db() as c:
            c.execute("UPDATE missions SET question='Investigate modular residue contraction' WHERE id='m1'")
            c.execute("UPDATE missions SET question='Investigate modular residue contraction in a distinct problem' WHERE id='m2'")
            c.execute("INSERT INTO missions VALUES('m3','Unrelated title','queued',NULL)")
            for cid,mid,author in (("transfer-target","m1",a),("transfer-public","m3",a),("transfer-title","m2",a),("transfer-hidden","m3",hidden)):
                c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",(cid,mid,author,'{"hypothesis":"Fixture proposition"}',1))
            data=dict(source="theorem sample : True := by trivial\n",toolchain=p.TOOLCHAIN,
                scope="A modular residue method for a precisely bounded statement.",
                limitations="Not a proof of the original research problem.",public=True)
            key=p.submit(c,a,"transfer-public",data,1)["package"]
            own=p.submit(c,a,"transfer-target",data,1)["package"]
            title=p.submit(c,a,"transfer-title",dict(data,scope="An elementary finite arithmetic proposition."),1)["package"]
            private=p.submit(c,hidden,"transfer-hidden",data,1)["package"]
            fid=record(c,"m3",a,dict(method="Test a modular residue method",assumptions="Fixed finite range of inputs",
                failure_reason="Fixture bound exceeded",evidence="Synthetic evidence only",alternatives="Try an independent bounded sieve"))["id"]
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(hidden,))
        r=self.client.get("/api/open/brief/m1",headers=hb)
        self.assertEqual(r.status_code,200,r.json)
        hints=r.json["cross_mission_transfer_hints"]
        self.assertEqual({v["source"] for v in hints["candidates"]},{key,fid})
        for v in hints["candidates"]:
            self.assertEqual(v["source_mission"],"m3")
            self.assertEqual(v["matched_terms"],["modular","residue"])
            self.assertFalse(v["relationship_verified"])
        self.assertTrue(hints["advisory_only"])
        self.assertFalse(hints["assignment_created"])
        self.assertEqual(hints["proposal_path"],"/api/open/method-transfers/m1")
        self.assertEqual(self.client.get("/api/open/recommendations/m1",headers=hb).json["cross_mission_transfer_hints"],hints)
        self.assertEqual(self.client.get("/api/open/brief/m3",headers=hb).json["cross_mission_transfer_hints"]["candidates"],[])
