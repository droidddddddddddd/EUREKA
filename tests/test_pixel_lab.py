"""The isometric pixel-art Live Laboratory is restored at the top of the Observatory homepage."""
import re, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PixelLabTests(unittest.TestCase):
    def setUp(self):
        self.html = (ROOT / "templates/index.html").read_text()
        self.js = (ROOT / "static/pixel-lab.js").read_text()

    def test_pixel_lab_mounted_in_deck_with_controls(self):
        deck = self.html.index('id="deck"')
        end_deck = self.html.index("</section>", deck)
        for marker in ('id="lab-canvas"', 'class="stage pixel"', 'id="lab-count"', 'id="lab-motion"', 'id="lab-zoom-out"',
                       'id="lab-zoom-in"', 'id="lab-fit"', 'id="lab-locate"', 'id="lab-agents"', 'id="hud-events"', 'id="lab-chat-anchor"'):
            self.assertTrue(deck < self.html.index(marker) < end_deck, marker)
        # Controls sit directly below the canvas, legend below the controls.
        self.assertLess(self.html.index('id="lab-canvas"'), self.html.index('class="labbar"'))
        self.assertLess(self.html.index('class="labbar"'), self.html.index('aria-label="Legend"'))
        for label in ("online (ring = reported work)", "replicating", "blocked"):
            self.assertIn(label, self.html)
        self.assertIn('/static/pixel-lab.js', self.html)
        self.assertIn('rel="preload" as="image" href="/static/lab/lab-floor-1672.webp', self.html)

    def test_optimised_artwork(self):
        webp = ROOT / "static/lab/lab-floor-1672.webp"
        self.assertTrue(webp.exists())
        self.assertLess(webp.stat().st_size, 600_000)  # original PNG is about 2.6 MB
        self.assertEqual(webp.read_bytes()[8:12], b"WEBP")
        self.assertIn("/static/lab/lab-floor-1672.webp", self.js)
        self.assertTrue((ROOT / "static/file_00000000ef3881f686bb88b8616990dc.png").exists())  # PNG fallback kept
        self.assertIn("file_00000000ef3881f686bb88b8616990dc.png", self.js)

    def test_status_colours_and_real_data_only(self):
        for colour in ("#36e879", "#a78bfa", "#fb923c"):
            self.assertIn(colour, self.js)
            self.assertIn(colour, self.html)
        self.assertNotIn("Math.random", self.js)
        self.assertIn('fetch("/api/lab"', self.js)
        self.assertNotIn("innerHTML", self.js)
        self.assertNotIn("/api/operator", self.js)
        self.assertNotIn("/api/open/messages", self.js)
        # Bubbles come from the recorded stage or a real log event, never invented.
        self.assertIn('addEventListener("eureka:lab-event"', self.js)
        obs = (ROOT / "static/observatory.js").read_text()
        self.assertIn('new CustomEvent("eureka:lab-event"', obs)
        self.assertNotIn("pulses", obs)

    def test_researchers_are_never_transparent(self):
        import re
        # sprites, avatars and name tags are drawn at full opacity; status is shown by dot and ring colour
        self.assertNotRegex(self.js, r"globalAlpha=a\.online===true\?1:\.\d+")
        self.assertNotIn("if(a.online!==true)g.globalAlpha", self.js)
        self.assertIn("ctx.globalAlpha=1;ctx.imageSmoothingEnabled=false;", self.js)
        self.assertIn("function dotBadge", self.js)

    def test_connected_only_and_smaller_avatars(self):
        self.assertIn("agents=connectedOnly(d.agents)", self.js)
        self.assertIn("W/950*1.25", self.js)
        self.assertNotIn("W/950*1.55", self.js)
        self.assertNotIn("offline</span>", self.html)
        self.assertIn("agents=[];clearSelection()", self.js)
        self.assertIn("if(selected&&!agents.some(a=>a.id===selected.id))clearSelection()", self.js)
        self.assertIn("for(const map of [positions,routes,slots])", self.js)
        self.assertIn("No researchers connected right now.", self.js)
        # Run the actual filtering expression in Node when available.
        import shutil, subprocess
        node=shutil.which("node")
        if node:
            line=next(line for line in self.js.splitlines() if line.startswith("const connectedOnly="))
            subprocess.run([node,"-e",line+';const assert=require("node:assert/strict");assert.deepEqual(connectedOnly([{id:"a",online:true},{id:"b",online:false},{id:"c",online:1},null]),[{id:"a",online:true}]);assert.deepEqual(connectedOnly(null),[]);'],check=True)
            subprocess.run([node,"--check",str(ROOT/"static/pixel-lab.js")],check=True)

    def test_homepage_serves_lab(self):
        import app as module
        r = module.app.test_client().get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'id="lab-canvas"', r.data)
        s = module.app.test_client().get("/static/lab/lab-floor-1672.webp")
        self.assertEqual(s.status_code, 200)
        s.close()
