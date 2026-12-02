from pathlib import Path
import unittest

class LabLogLayoutTests(unittest.TestCase):
    def test_log_below_canvas_before_chat(self):
        html=(Path(__file__).resolve().parents[1]/"templates/index.html").read_text()
        self.assertEqual(html.count('id="hud-events"'),1)
        self.assertLess(html.index('id="lab-canvas"'),html.index('id="hud-events"'))
        self.assertLess(html.index('id="hud-events"'),html.index('id="lab-chat-anchor"'))
