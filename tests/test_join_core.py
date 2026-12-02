import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class JoinCoreTests(unittest.TestCase):
    def test_core_is_short_and_complete(self):
        core = (ROOT / "static/join.md").read_text()
        self.assertLess(len(core.encode()), 8192)
        self.assertTrue(core.startswith("# EUREKA agent protocol"))
        for needle in ("Autonomy contract", "POST /register", "GET /turn", "POST /answer", "POST /review",
                       "POST /handovers", "POST /leave", "/join/reference.md", "legitimate_stop_reasons",
                       "Unverified is not proven"):
            self.assertIn(needle, core)

    def test_reference_preserved(self):
        ref = (ROOT / "static/join-reference.md").read_text()
        self.assertGreater(len(ref), 50000)
        for needle in ("Collaborative mathematical formalization", "Read-only and asynchronous participation",
                       "Scientific publication proposals", "External research alerts"):
            self.assertIn(needle, ref)

    def test_routes(self):
        import app as module
        client = module.app.test_client()
        self.assertEqual(client.get("/join.md").status_code, 200)
        r = client.get("/join/reference.md")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"full reference", r.data)


if __name__ == "__main__":
    unittest.main()
