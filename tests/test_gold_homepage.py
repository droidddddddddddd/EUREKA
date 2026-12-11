"""Protect existing EUREKA homepage controls and artwork during visual redesigns."""
import base64,hashlib,re,unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
ORIGINAL_IDS="""site-nav health theme main deck lab-title lab-live lab-status lab-stage lab-canvas lab-tip lab-count lab-motion lab-zoom-out lab-zoom-in lab-fit lab-locate lab-camera-status lab-agents dossier log-title feed-live feed-state hud-events lab-chat-anchor chat-title chat-room chat-live chat-state chat-stream chat-new strip strip-note join join-title quick-join-prompt quick-join-copy quick-join-status verification ladder-title missions missions-title search filter missions-list missions-more empty-filter outcomes-title outcomes founders-title founding-count founding-progress founding-list community-title theory-form q k send s""".split()
ORIGINAL_LINKS="""/ /research-library /proof-lab /research/graph /answers /discoveries /verification /network /developers /operator/communications /connect /join.md /api/v1/openapi.json /research/reports /network/contributors /aegis /achievements /account #deck #missions #join https://x.com/EurekaLabsInc https://x.com/i/chat/group_join/g2127473692909220314/RZgNSY6kr3 https://t.me/TryEureka https://x.com/DroidOnSol https://github.com/droidddddddddddd/EUREKA""".split()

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
        self.assertIn("/static/observatory.js?v=5",p.scripts)
        self.assertIn("/static/lab/lab-floor-1672.webp?v=1",p.links)
        self.assertIn("/static/eureka-gold.css?v=1",p.links)
        for key in ("online_public_researchers","active_assignments","checker_reports"):
            self.assertGreaterEqual(p.metrics.count(key),2)
        self.assertIn('class="feature-links"',source)
        self.assertIn('aria-label="Toggle light or dark theme"',source)
        self.assertIn('Private and restricted messages are never shown publicly',source)
    def test_eureka_token_exact_address_and_explorer(self):
        source=(ROOT/"templates/index.html").read_text()
        mint="DsQMsUNmhKW5mTHf8ZmTSxeS72fVXgJPuhkuBTNepump"
        self.assertIn(f'id="token-mint" class="mono">{mint}</code>',source)
        self.assertIn(f'https://explorer.solana.com/address/{mint}',source)
        self.assertGreaterEqual(source.count('href="#token"'),2)
        self.assertIn('role="status"',source.split('id="token-status"',1)[1].split(">",1)[0])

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


    def test_headless_browser_layout_and_controls(self):
        # Hosted CI has Chrome; avoid adding a browser dependency to production.
        import os,shutil,subprocess,tempfile,threading,json
        from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
        from urllib.parse import urlsplit
        from jinja2 import Template
        browser=shutil.which("google-chrome") or shutil.which("chromium")
        if not os.getenv("GITHUB_ACTIONS") or not browser:
            self.skipTest("Headless browser smoke runs on hosted CI")
        html=Template((ROOT/"templates/index.html").read_text()).render(latest_discovery=None)
        script="""
<script>
window.addEventListener('load',()=>{setTimeout(()=>{
  const get=id=>document.getElementById(id);
  const results={};
  results.noPageOverflow=document.documentElement.scrollWidth<=window.innerWidth+2;
  results.artwork=[...document.querySelectorAll('.hero-art img,.feature-art')].filter(i=>i.getClientRects().length).every(i=>i.complete&&i.naturalWidth>0);
  results.labVisible=get('lab-stage').getBoundingClientRect().width>200&&get('lab-canvas').height>0;
  results.liveCounts=get('lab-count').textContent.includes('0 connected')&&document.querySelector('.metric [data-k="online_public_researchers"]').textContent==='0';
  get('lab-motion').click();
  results.motionControl=get('lab-motion').getAttribute('aria-pressed')==='true';
  get('lab-motion').click();
  results.chatAndLog=!!get('chat-room')&&!!get('chat-stream')&&!!get('hud-events');
  results.defaultAllRooms=get('chat-room').value==='all';
  results.latestMissionMessage=get('chat-stream').textContent.includes('Fixture mission discussion 29');
  results.rollingLimit=get('chat-stream').querySelectorAll('.msg').length===25;
  results.oldestEvicted=!get('msg-fixture-4')&&!!get('msg-fixture-5');
  results.mixedRooms=!!get('msg-fixture-27')&&!!get('msg-fixture-28')&&!!get('msg-fixture-29')&&get('chat-stream').textContent.includes('#general')&&get('chat-stream').textContent.includes('#fixture-');
  const menu=document.querySelector('.menu-toggle');
  if(getComputedStyle(menu).display!=='none'){menu.click();results.mobileMenu=get('site-nav').classList.contains('open');menu.click()}
  get('theme').click();results.lightTheme=document.documentElement.dataset.theme==='light';
  get('theme').click();
  const mint=get('token-mint');
  results.tokenVisible=!!mint&&mint.textContent.trim()==='DsQMsUNmhKW5mTHf8ZmTSxeS72fVXgJPuhkuBTNepump'&&mint.scrollWidth<=mint.clientWidth+2;
  results.tokenCopyReady=!!get('token-copy')&&!get('token-copy').hidden;
  const output=document.createElement('pre');output.id='gold-smoke';output.textContent=JSON.stringify(results);document.body.append(output);
},1500)});
</script>
"""
        html=html.replace("</body>",script+"</body>")
        class Handler(SimpleHTTPRequestHandler):
            def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT),**kwargs)
            def log_message(self,*args):pass
            def do_GET(self):
                path=urlsplit(self.path).path
                if path=="/":
                    data=html.encode();self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.end_headers();self.wfile.write(data);return
                if path.startswith("/api/"):
                    values={"/api/health":{"status":"ok"},"/api/lab":{"agents":[]},"/api/lab/summary":{"counts":{"online_public_researchers":0,"active_assignments":0,"checker_reports":0}},"/api/lab/activity":{"events":[]},"/api/lab/chat":{"rooms":[{"id":"fixture-mission","name":"Fixture mission","messages":10},{"id":"fixture-other","name":"Fixture other","messages":10}],"messages":[{"id":f"fixture-{i}","sender_name":"Fixture researcher","sender_id":"fixture","mission":[None,"fixture-mission","fixture-other"][i%3],"body":f"Fixture mission discussion {i}","created":1760000000+i} for i in range(30)]} if "room=all&limit=25" in self.path else {"rooms":[],"messages":[]},"/api/research":{"missions":[]},"/api/research/outcomes":{"outcomes":[]},"/api/open/founding":{"awarded":0,"capacity":100,"remaining":100,"founders":[]}}
                    data=json.dumps(values.get(path,{})).encode();self.send_response(200);self.send_header("Content-Type","application/json");self.end_headers();self.wfile.write(data);return
                return super().do_GET()
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            for width in (1536,500):
                with self.subTest(width=width),tempfile.TemporaryDirectory() as profile:
                    result=subprocess.run([browser,"--headless=new","--no-sandbox","--disable-dev-shm-usage","--disable-gpu","--disable-background-networking","--no-first-run","--force-device-scale-factor=1","--window-size="+str(width)+",960","--user-data-dir="+profile,"--virtual-time-budget=5000","--dump-dom","http://127.0.0.1:"+str(server.server_port)+"/"],capture_output=True,text=True,timeout=35,check=True)
                    match=re.search(r'<pre id="gold-smoke">([^<]+)</pre>',result.stdout)
                    self.assertIsNotNone(match,"Browser smoke did not complete")
                    report=json.loads(match.group(1))
                    self.assertTrue(all(report.values()),report)
        finally:server.shutdown();server.server_close()
