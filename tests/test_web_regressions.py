import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from jinja2 import Environment, FileSystemLoader
import engine
from research_agenda import CRYPTO_TRACKS

class WebRegressions(unittest.TestCase):
    def test_templates_parse(self):
        env = Environment(loader=FileSystemLoader(str(Path(__file__).resolve().parents[1] / "templates")))
        for name in env.list_templates(extensions=["html"]):
            with self.subTest(template=name):
                source, _, _ = env.loader.get_source(env, name)
                env.parse(source)

    def test_defensive_mission_deduplication(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"DATABASE_URL": ""}), patch.object(engine, "DB", str(Path(tmp) / "test.db")):
                questions = ["RSA-2048 cryptographic resilience: "+code+" — "+objective
                             for code, objective in CRYPTO_TRACKS if code in ("CR-104", "CR-105")]
                self.assertEqual(len(questions), 2)
                for _ in range(2):
                    for question in questions:
                        engine.submit(question)
                with engine.connect() as c:
                    rows = c.execute("SELECT question,status FROM missions").fetchall()
                    self.assertEqual({(r[0],r[1]) for r in rows}, {(q,"queued") for q in questions})
                    self.assertEqual(len(rows), 2)

if __name__ == "__main__":
    unittest.main()
