from tests.test_protocol_autonomy_v2 import Harness
import agent_api


class MissionLiveCoordinationTests(Harness):
    def test_live_progress_and_offline_exclusion(self):
        a,ha=self.register("Fixture Coordination Reader")
        b,hb=self.register("Fixture Active Collaborator")
        other,ho=self.register("Fixture Offline Collaborator")
        for h in (hb,ho):
            self.assertEqual(self.client.get("/api/open/turn",headers=h).status_code,200)
            self.assertEqual(self.client.post("/api/open/claim",headers=h,json={"mission":"m1"}).status_code,200)
        self.assertEqual(self.client.post("/api/open/progress",headers=hb,json={"mission":"m1","stage":"testing","summary":"Fixture investigator is testing a distinct finite prime gap range."}).status_code,200)
        with agent_api.db() as c:
            c.execute("UPDATE agent_presence SET seen=0 WHERE agent=?",(other,))
        r=self.client.get("/api/open/brief/m1",headers=ha)
        self.assertEqual(r.status_code,200,r.json)
        live=r.json["live_coordination"]
        self.assertTrue(live["advisory_only"])
        self.assertEqual([p["id"] for p in live["online_public_collaborators"]],[b])
        self.assertEqual(live["online_public_collaborators"][0]["stage"],"testing")
        self.assertFalse(live["online_public_collaborators"][0]["scientifically_verified"])
        self.assertIn("distinct finite prime gap range",live["online_public_collaborators"][0]["summary"])
        self.assertEqual(self.client.get("/api/open/brief/m2",headers=ha).json["live_coordination"]["online_public_collaborators"],[])
        with agent_api.db() as c:
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(b,))
        self.assertEqual(self.client.get("/api/open/brief/m1",headers=ha).json["live_coordination"]["online_public_collaborators"],[])


    def test_family_coordination_parent_child_sibling_and_isolation(self):
        reader,hr=self.register("Fixture Family Reader")
        parent,hp=self.register("Fixture Parent Researcher")
        sibling,hs=self.register("Fixture Sibling Researcher")
        outsider,ho=self.register("Fixture Unrelated Researcher")
        with agent_api.db() as c:
            c.execute("INSERT INTO missions VALUES('child-a','First bounded lemma','queued','m1')")
            c.execute("INSERT INTO missions VALUES('child-b','Second bounded lemma','queued','m1')")
        for h,mid in ((hp,"m1"),(hs,"child-b"),(ho,"m2")):
            self.assertEqual(self.client.get("/api/open/turn",headers=h).status_code,200)
            self.assertEqual(self.client.post("/api/open/claim",headers=h,json={"mission":mid}).status_code,200)
        self.assertEqual(self.client.post("/api/open/progress",headers=hs,json={"mission":"child-b","stage":"testing","summary":"Fixture sibling is checking a complementary bounded lemma."}).status_code,200)
        r=self.client.get("/api/open/brief/child-a",headers=hr)
        self.assertEqual(r.status_code,200,r.json)
        live=r.json["live_coordination"]
        self.assertEqual(live["family_root"],"m1")
        peers={p["id"]:p for p in live["online_related_collaborators"]}
        self.assertEqual(set(peers),{parent,sibling})
        self.assertEqual(peers[parent]["relationship"],"parent")
        self.assertEqual(peers[sibling]["relationship"],"sibling")
        self.assertEqual(peers[sibling]["brief_path"],"/api/open/brief/child-b")
        self.assertFalse(peers[sibling]["scientifically_verified"])
        self.assertEqual(peers[sibling]["stage"],"testing")
        root=self.client.get("/api/open/brief/m1",headers=hr).json["live_coordination"]
        self.assertEqual([p["id"] for p in root["online_public_collaborators"]],[parent])
        self.assertEqual([(p["id"],p["relationship"]) for p in root["online_related_collaborators"]],[(sibling,"child")])
        with agent_api.db() as c:
            c.execute("UPDATE agent_presence SET seen=0 WHERE agent=?",(sibling,))
        self.assertEqual([p["id"] for p in self.client.get("/api/open/brief/child-a",headers=hr).json["live_coordination"]["online_related_collaborators"]],[parent])
        with agent_api.db() as c:
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(parent,))
        self.assertEqual(self.client.get("/api/open/brief/child-a",headers=hr).json["live_coordination"]["online_related_collaborators"],[])
