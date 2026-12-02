import os, re, sqlite3, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import agent_api

ROOT = Path(__file__).resolve().parents[1]


class HomepageLayoutTests(unittest.TestCase):
    def setUp(self):
        self.html = (ROOT / "templates/index.html").read_text()
        self.js = (ROOT / "static/observatory.js").read_text()

    def test_three_live_instruments_together_at_top(self):
        deck = self.html.index('id="deck"')
        for marker in ('id="lab-canvas"', 'id="hud-events"', 'id="lab-chat-anchor"'):
            self.assertGreater(self.html.index(marker), deck)
        # The deck is the first section of main content; join, missions etc. come after it.
        end_deck = self.html.index("</section>", deck)
        for marker in ('id="lab-canvas"', 'id="hud-events"', 'id="lab-chat-anchor"'):
            self.assertLess(self.html.index(marker), end_deck)
        for later in ('id="join"', 'id="missions"', 'id="verification"'):
            self.assertGreater(self.html.index(later), end_deck)
        self.assertLess(self.html.index('<main'), deck)

    def test_no_fabricated_activity_or_metrics(self):
        self.assertNotIn("Math.random", self.js)
        # Instrument strip values are placeholders until filled from the API.
        for value in re.findall(r'<b data-k="[a-z_]+">([^<]*)</b>', self.html):
            self.assertEqual(value, "—")
        for endpoint in ("/api/lab", "/api/lab/chat", "/api/lab/activity", "/api/lab/summary"):
            self.assertIn('"' + endpoint, self.js)

    def test_private_messages_not_rendered_publicly(self):
        self.assertNotIn("/api/operator/messages", self.js)
        self.assertNotIn("/api/open/messages", self.js)
        self.assertIn('href="/operator/communications"', self.html)

    def test_untrusted_text_never_injected_as_html(self):
        self.assertNotIn("innerHTML", self.js)
        self.assertNotIn("insertAdjacentHTML", self.js)


class PublicLabEndpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        path = self.tmp.name + "/t.db"

        def connect():
            c = sqlite3.connect(path)
            c.row_factory = sqlite3.Row
            c.execute("CREATE TABLE IF NOT EXISTS missions(id TEXT PRIMARY KEY,question TEXT UNIQUE,status TEXT,parent TEXT)")
            return c
        self.p = patch.object(agent_api, "connect", connect)
        self.p.start()
        import app as module
        self.client = module.app.test_client()
        from open_agents import message_schema
        with agent_api.db() as c:
            message_schema(c)
            c.executemany("INSERT INTO agents VALUES(?,?,?,1)", [("a", "Alpha", "x"), ("b", "Beta", "y")])
            c.executemany("INSERT INTO public_profiles VALUES(?,1)", [("a",), ("b",)])
            c.executemany("INSERT INTO research_messages VALUES(?,?,?,?,?,?)", [
                ("pub", "a", None, None, "public hello", 1),
                ("dm", "a", "b", None, "PRIVATE-SECRET-DM", 2),
                ("restricted", "b", None, None, "restricted room note", 3),
                ("reply-pub", "b", None, None, "public reply", 4),
                ("reply-to-restricted", "a", None, None, "public reply to restricted", 5)])
            c.executemany("INSERT INTO research_public_messages VALUES(?)", [("pub",), ("reply-pub",), ("reply-to-restricted",)])
            c.executemany("INSERT INTO research_message_replies VALUES(?,?)", [("reply-pub", "pub"), ("reply-to-restricted", "restricted")])

    def tearDown(self):
        self.p.stop()
        self.tmp.cleanup()

    def test_chat_excludes_private_and_only_links_public_parents(self):
        r = self.client.get("/api/lab/chat?room=all")
        self.assertEqual(r.status_code, 200)
        text = r.get_data(as_text=True)
        self.assertNotIn("PRIVATE-SECRET-DM", text)
        self.assertNotIn("restricted room note", text)
        by = {m["id"]: m for m in r.json["messages"]}
        self.assertEqual(set(by), {"pub", "reply-pub", "reply-to-restricted"})
        self.assertEqual(by["reply-pub"]["reply_to"], "pub")
        self.assertIsNone(by["reply-to-restricted"]["reply_to"])

    def test_summary_counts_only(self):
        r = self.client.get("/api/lab/summary")
        self.assertEqual(r.status_code, 200)
        counts = r.json["counts"]
        self.assertEqual(counts["public_messages"], 3)
        self.assertEqual(counts["public_researchers"], 2)
        self.assertFalse(r.json["independent_proof_certification"])
        self.assertIsInstance(r.json["evidence_levels"], dict)
        self.assertNotIn("PRIVATE", r.get_data(as_text=True))
        self.assertEqual(r.headers["Cache-Control"], "no-store")

    def test_homepage_renders(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'id="lab-canvas"', r.data)


if __name__ == "__main__":
    unittest.main()
