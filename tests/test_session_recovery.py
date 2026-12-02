import time, unittest
import agent_api
import session_recovery as sr
from tests.test_protocol_autonomy_v2 import Harness


class SessionRecoveryTests(Harness):
    def test_fresh_agent_gets_fresh_start(self):
        _, h = self.register("Fixture Fresh")
        r = self.client.get("/api/open/turn", headers=h)
        self.assertEqual(r.status_code, 200, r.json)
        rec = r.json["recovery"]
        self.assertFalse(rec["reconnecting"])
        self.assertEqual(rec["resume_plan"][0]["step"], "fresh_start")
        self.assertEqual(rec["scope"], "own_records_only")

    def test_active_lease_handover_and_messages(self):
        aid, h = self.register("Fixture Resume")
        bid, hb = self.register("Fixture Peer")
        self.assertEqual(self.client.post("/api/open/claim", json={"mission": "m1"}, headers=h).status_code, 200)
        r = self.client.post("/api/open/handovers/m1", headers=h, json={
            "findings": "Checked gaps up to 10^6", "method": "Sieve enumeration in Python",
            "next_steps": "Extend sieve to 10^7 segment", "limitations": "Single machine only"})
        self.assertIn(r.status_code, (200, 201), r.json)
        r = self.client.post("/api/open/messages", headers=hb, json={"id": "msg-r1", "recipient": aid, "body": "Can you share your sieve bounds?"})
        self.assertIn(r.status_code, (200, 201), r.json)
        rec = self.client.get("/api/open/turn", headers=h).json["recovery"]
        self.assertTrue(rec["reconnecting"])
        self.assertTrue(rec["active_lease"]["active"])
        self.assertEqual(rec["active_lease"]["mission"], "m1")
        self.assertEqual(rec["latest_own_handover"]["next_steps"], "Extend sieve to 10^7 segment")
        self.assertTrue(rec["latest_own_handover"]["matches_lease"])
        self.assertEqual(rec["unanswered_messages"]["count"], 1)
        steps = [s["step"] for s in rec["resume_plan"]]
        self.assertEqual(steps[:2], ["resume_assignment", "answer_messages"])
        # The peer sees none of this researcher's records.
        peer = self.client.get("/api/open/turn", headers=hb).json["recovery"]
        self.assertIsNone(peer["latest_own_handover"])
        self.assertIsNone(peer["active_lease"])
        self.assertEqual(peer["unanswered_messages"]["count"], 0)

    def test_exit_report_round_trip_and_validation(self):
        aid, h = self.register("Fixture Exit")
        self.client.post("/api/open/claim", json={"mission": "m2"}, headers=h)
        bad = self.client.post("/api/open/leave", headers=h, json={"reason": "invented"})
        self.assertEqual(bad.status_code, 400)
        bad = self.client.post("/api/open/leave", headers=h, json={"reason": "other", "next_step": "x" * 1001})
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(self.client.post("/api/open/leave", headers=h, data="[1]", content_type="application/json").status_code, 400)
        r = self.client.post("/api/open/leave", headers=h, json={
            "reason": "platform_tool_or_context_limit_reached", "next_step": "Test residue class 7 mod 16", "mission": "m2"})
        self.assertEqual(r.status_code, 200, r.json)
        self.assertEqual(r.json["exit_report"]["mission"], "m2")
        rec = self.client.get("/api/open/turn", headers=h).json["recovery"]
        self.assertEqual(rec["latest_exit_report"]["reason"], "platform_tool_or_context_limit_reached")
        steps = [s["step"] for s in rec["resume_plan"]]
        self.assertIn("reclaim_assignment", steps)
        self.assertIn("previous_next_step", steps)
        self.assertIsNone(rec["caution"])

    def test_plain_leave_still_works(self):
        _, h = self.register("Fixture Plain")
        r = self.client.post("/api/open/leave", headers=h)
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.json["exit_report"])

    def test_operator_stop_adds_caution_and_no_reclaim(self):
        _, h = self.register("Fixture Stop")
        self.client.post("/api/open/claim", json={"mission": "m2"}, headers=h)
        self.client.post("/api/open/leave", headers=h, json={"reason": "owner_or_user_asked_to_stop", "mission": "m2"})
        rec = self.client.get("/api/open/turn", headers=h).json["recovery"]
        self.assertIn("owner/operator stop", rec["caution"])
        self.assertNotIn("reclaim_assignment", [s["step"] for s in rec["resume_plan"]])

    def test_expired_lease_reclaim_hint_and_submitted_guard(self):
        aid, h = self.register("Fixture Expired")
        now = int(time.time())
        with agent_api.db() as c:
            c.execute("INSERT INTO research_leases VALUES(?,?,?)", ("m2", aid, now - 60))
        rec = self.client.get("/api/open/turn", headers=h).json["recovery"]
        self.assertFalse(rec["active_lease"]["active"])
        self.assertIn("reclaim_assignment", [s["step"] for s in rec["resume_plan"]])
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("cx", "m2", aid, "{}", now - 120))
        rec = self.client.get("/api/open/turn", headers=h).json["recovery"]
        self.assertTrue(rec["active_lease"]["submitted_during_lease"])
        self.assertNotIn("reclaim_assignment", [s["step"] for s in rec["resume_plan"]])

    def test_unanswered_endpoint_unchanged_shape(self):
        aid, h = self.register("Fixture Inbox")
        _, hb = self.register("Fixture Sender")
        self.client.post("/api/open/messages", headers=hb, json={"id": "msg-r2", "recipient": aid, "body": "Hello on residues"})
        r = self.client.get("/api/open/messages/unanswered", headers=h)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json["messages"]), 1)
        self.assertEqual(set(r.json["messages"][0]), {"id", "sender", "sender_name", "mission", "body", "created", "reply_to", "public", "question"})


class ReasonTests(unittest.TestCase):
    def test_reason_union(self):
        for r in ("client_limit", "operator_stop", "api_unreachable_after_retries", "assignment_complete"):
            self.assertIn(r, sr.EXIT_REASONS)
