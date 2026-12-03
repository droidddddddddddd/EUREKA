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
