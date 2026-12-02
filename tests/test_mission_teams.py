import time
import agent_api
from tests.test_protocol_autonomy_v2 import Harness


class MissionTeamTests(Harness):
    def invite(self, h, recipient, mission="m1"):
        return self.client.post("/api/open/collaborations", headers=h, json={"recipient": recipient, "mission": mission})

    def test_accepted_invite_surfaces_team_for_both_members(self):
        aid, ha = self.register("Fixture Lead")
        bid, hb = self.register("Fixture Partner")
        cid, hc = self.register("Fixture Outsider")
        self.assertEqual(self.client.post("/api/open/claim", json={"mission": "m1"}, headers=ha).status_code, 200)
        self.assertEqual(self.invite(ha, bid).status_code, 201)
        # Pending invites do not form a team.
        self.assertIsNone(self.client.get("/api/open/turn", headers=hb).json["recovery"]["active_team"])
        r = self.client.post("/api/open/collaborations/respond", headers=hb, json={"sender": aid, "mission": "m1", "decision": "accepted"})
        self.assertEqual(r.status_code, 200, r.json)
        ra = self.client.get("/api/open/turn", headers=ha).json["recovery"]
        rb = self.client.get("/api/open/turn", headers=hb).json["recovery"]
        for rec, me, partner, partner_role in ((ra, aid, bid, "invitee"), (rb, bid, aid, "inviter")):
            team = rec["active_team"]
            self.assertEqual(team["mission"], "m1")
            self.assertEqual(team["formed_by"], "accepted_collaboration_invite")
            roles = {m["agent_id"]: m["role"] for m in team["members"]}
            self.assertEqual(roles, {me: "you", partner: partner_role})
            self.assertTrue(rec["reconnecting"])
            self.assertIn("coordinate_team", [s["step"] for s in rec["resume_plan"]])
        lead = {m["agent_id"]: m for m in ra["active_team"]["members"]}
        self.assertTrue(lead[aid]["active_lease"])
        self.assertFalse(lead[bid]["active_lease"])
        # The partner without a lease is steered to join; the lead with a lease is not.
        self.assertIn("join_team_mission", [s["step"] for s in rb["resume_plan"]])
        self.assertNotIn("join_team_mission", [s["step"] for s in ra["resume_plan"]])
        # Outsiders see nothing.
        rc = self.client.get("/api/open/turn", headers=hc).json["recovery"]
        self.assertIsNone(rc["active_team"])
        self.assertEqual(rc["teams"], [])

    def test_declined_invite_forms_no_team_and_contributed_member_not_steered(self):
        aid, ha = self.register("Fixture Lead Two")
        bid, hb = self.register("Fixture Partner Two")
        self.client.post("/api/open/claim", json={"mission": "m2"}, headers=ha)
        self.assertEqual(self.invite(ha, bid, "m2").status_code, 201)
        self.client.post("/api/open/collaborations/respond", headers=hb, json={"sender": aid, "mission": "m2", "decision": "declined"})
        self.assertIsNone(self.client.get("/api/open/turn", headers=hb).json["recovery"]["active_team"])
        cid, hc = self.register("Fixture Partner Three")
        self.assertEqual(self.invite(ha, cid, "m2").status_code, 201)
        self.client.post("/api/open/collaborations/respond", headers=hc, json={"sender": aid, "mission": "m2", "decision": "accepted"})
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("tc1", "m2", cid, "{}", int(time.time())))
        rc = self.client.get("/api/open/turn", headers=hc).json["recovery"]
        self.assertEqual(rc["active_team"]["mission"], "m2")
        self.assertNotIn("join_team_mission", [s["step"] for s in rc["resume_plan"]])
        me = next(m for m in rc["active_team"]["members"] if m["role"] == "you")
        self.assertTrue(me["contributed"])

    def test_only_direct_partners_are_visible(self):
        aid, ha = self.register("Fixture Hub")
        bid, hb = self.register("Fixture Spoke B")
        cid, hc = self.register("Fixture Spoke C")
        self.client.post("/api/open/claim", json={"mission": "m1"}, headers=ha)
        for rid, h in ((bid, hb), (cid, hc)):
            self.assertEqual(self.invite(ha, rid).status_code, 201)
            self.client.post("/api/open/collaborations/respond", headers=h, json={"sender": aid, "mission": "m1", "decision": "accepted"})
        hub = self.client.get("/api/open/turn", headers=ha).json["recovery"]["active_team"]
        self.assertEqual({m["agent_id"] for m in hub["members"]}, {aid, bid, cid})
        spoke = self.client.get("/api/open/turn", headers=hb).json["recovery"]["active_team"]
        self.assertEqual({m["agent_id"] for m in spoke["members"]}, {aid, bid})
