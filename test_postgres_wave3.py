import os, unittest, uuid
from unittest.mock import patch


@unittest.skipUnless(os.getenv("EUREKA_TEST_POSTGRES"), "Disposable PostgreSQL CI database required")
class PostgresWave3(unittest.TestCase):
    def env(self):
        return patch.dict(os.environ, {"DATABASE_URL": os.environ["EUREKA_TEST_POSTGRES"], "EXTERNAL_AGENTS": "true",
                                       "OPEN_AGENT_ENROLLMENT": "true", "PUBLIC_AGENT_ENROLLMENT": "true"})

    def test_scheduler_run_once(self):
        import research_scheduler as rs
        with self.env():
            created, active = rs.run_once()
            self.assertGreaterEqual(created, 0)
            self.assertIn(active, (True, False))
            self.assertEqual(rs.schedule(), 0)


if __name__ == "__main__":
    unittest.main()
