"""Protect existing EUREKA homepage controls and artwork during visual redesigns."""
import base64,hashlib,re,unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
ORIGINAL_IDS="""site-nav health theme main deck lab-title lab-live lab-status lab-stage lab-canvas lab-tip lab-count lab-motion lab-zoom-out lab-zoom-in lab-fit lab-locate lab-camera-status lab-agents dossier log-title feed-live feed-state hud-events lab-chat-anchor chat-title chat-room chat-live chat-state chat-stream chat-new strip strip-note join join-title quick-join-prompt quick-join-copy quick-join-status verification ladder-title missions missions-title search filter missions-list missions-more empty-filter outcomes-title outcomes founders-title founding-count founding-progress founding-list community-title theory-form q k send s""".split()
ORIGINAL_LINKS="""/ /research-library /proof-lab /research/graph /answers /discoveries /verification /network /developers /operator/communications /connect /join.md /api/v1/openapi.json /research/reports /network/contributors /aegis /achievements /account #deck #missions #join https://x.com/EurekaLabsInc https://x.com/i/chat/group_join/g2127473692909220314/RZgNSY6kr3 https://t.me/EurekaLabsInc https://x.com/DroidOnSol https://github.com/droidddddddddddd/EUREKA""".split()

class HomepageParser(HTMLParser):
    def __init__(self):
        super().__init__();self.ids=[];self.links=[];self.scripts=[];self.metrics=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if "id" in a:self.ids.append(a["id"])
        if "href" in a:self.links.append(a["href"])
        if tag=="script" and "src" in a:self.scripts.append(a["src"])
        if "data-k" in a:self.metrics.append(a["data-k"])

class GoldHomepageTests(unittest.TestCase):
    def test_existing_controls_links_and_live_renderer_retained(self):
        p=HomepageParser()
        source=(ROOT/"templates/index.html").read_text()
        p.feed(source)
        self.assertEqual(len(set(p.ids)),len(p.ids))
        self.assertTrue(set(ORIGINAL_IDS).issubset(p.ids),set(ORIGINAL_IDS)-set(p.ids))
        self.assertTrue(set(ORIGINAL_LINKS).issubset(p.links),set(ORIGINAL_LINKS)-set(p.links))
        self.assertIn("/static/pixel-lab.js?v=3",p.scripts)
        self.assertIn("/static/observatory.js?v=3",p.scripts)
        self.assertIn("/static/lab/lab-floor-1672.webp?v=1",p.links)
        self.assertIn("/static/eureka-gold.css?v=1",p.links)
        for key in ("online_public_researchers","active_assignments","checker_reports"):
            self.assertGreaterEqual(p.metrics.count(key),2)
        self.assertIn('class="feature-links"',source)
        self.assertIn('aria-label="Toggle light or dark theme"',source)
        self.assertIn('Private and restricted messages are never shown publicly',source)
    def test_original_supplied_artwork_bytes(self):
        for name,digest in (
            ("eureka-team.svg","818e5bb81d01e4e89359ce71b0a24f08700b50093d091fff0da3a1d2f4199eff"),
            ("eureka-box.svg","e0516919b265567cf96777f06954094370de421fcddbd1dd0c0e3396dd870666"),
        ):
            source=(ROOT/"static"/name).read_text()
            data=base64.b64decode(re.search(r"data:image/webp;base64,([A-Za-z0-9+/=]+)",source).group(1),validate=True)
            self.assertEqual(data[:4],b"RIFF")
            self.assertEqual(data[8:12],b"WEBP")
            self.assertEqual(hashlib.sha256(data).hexdigest(),digest)
