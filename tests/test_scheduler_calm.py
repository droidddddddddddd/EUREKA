import os, time, unittest
from unittest.mock import patch
import agent_api
import research_scheduler as rs
from tests.test_protocol_autonomy_v2 import Harness


class IntervalTests(unittest.TestCase):
    def test_defaults_and_overrides(self):
        with patch.dict(os.environ, {}, clear=False):
            for k in ("EUREKA_SCHEDULER_INTERVAL_S", "EUREKA_SCHEDULER_ACTIVE_INTERVAL_S"):
                os.environ.pop(k, None)
            self.assertEqual(rs.next_sleep(False), 1800)
            self.assertEqual(rs.next_sleep(True), 300)
        with patch.dict(os.environ, {"EUREKA_SCHEDULER_INTERVAL_S": "300"}):
            self.assertEqual(rs.next_sleep(False), 300)  # rollback to the previous fixed interval
        with patch.dict(os.environ, {"EUREKA_SCHEDULER_INTERVAL_S": "5", "EUREKA_SCHEDULER_ACTIVE_INTERVAL_S": "junk"}):
            self.assertEqual(rs.next_sleep(False), 60)  # floor
            self.assertEqual(rs.next_sleep(True), 300)


class SchedulerTests(Harness):
    def test_recently_active_and_honest_created_count(self):
        aid, h = self.register("Fixture Scheduler")
        now = int(time.time())
        with agent_api.db() as c:
            self.assertFalse(rs.recently_active(c, now, 900))
            # Two roots with contributions: continuation questions are identical per kind, so only
            # one mission per kind can exist (question is UNIQUE); the rest must not be counted.
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("r1", "m1", aid, "{}", now))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)", ("r2", "m2", aid, "{}", now))
        with agent_api.db() as c:
            before = c.execute("SELECT COUNT(*) FROM missions").fetchone()[0]
        first = rs.schedule()
        with agent_api.db() as c:
            after = c.execute("SELECT COUNT(*) FROM missions").fetchone()[0]
            n = c.execute("SELECT COUNT(*) FROM missions WHERE question LIKE 'Research continuation:%'").fetchone()[0]
        self.assertEqual(first, after - before)  # count only rows actually inserted
        self.assertEqual(n, 2)
        self.assertEqual(rs.schedule(), 0)
        self.client.post("/api/open/heartbeat", headers=h)
        with agent_api.db() as c:
            self.assertTrue(rs.recently_active(c, int(time.time()), 900))
        created, active = rs.run_once()
        self.assertEqual(created, 0)
        self.assertTrue(active)
