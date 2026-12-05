"""Site-wide skin coverage: never replace existing page controls or research content."""
import os, re, json, shutil, subprocess, tempfile, threading, unittest
from pathlib import Path
from html.parser import HTMLParser
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlsplit
from jinja2 import Environment, FileSystemLoader, select_autoescape
from site_theme import GoldLoader, decorate, STYLE, SCRIPT, MASTHEAD, RESTRICTED_MASTHEAD

ROOT=Path(__file__).resolve().parents[1]

class PageMarkup(HTMLParser):
    def __init__(self):
        super().__init__();self.ids=[];self.scripts=[];self.links=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if "id" in a:self.ids.append(a["id"])
        if tag=="script" and "src" in a:self.scripts.append(a["src"])
        if "href" in a:self.links.append(a["href"])

def environment():
    return Environment(loader=GoldLoader(FileSystemLoader(ROOT/"templates")),
        autoescape=select_autoescape(("html",)))

class SiteGoldTests(unittest.TestCase):
    def test_all_full_page_templates_and_original_markup(self):
        env=environment()
        names=env.list_templates(extensions=["html"])
        self.assertGreaterEqual(len(names),35)
        for name in names:
            with self.subTest(template=name):
                original=(ROOT/"templates"/name).read_text()
                actual,_,_=env.loader.get_source(env,name)
                if name=="index.html":
                    self.assertEqual(actual,original)
                    continue
                if "</head>" not in original.lower() or "<body" not in original.lower():
                    self.fail("Unclassified HTML template: "+name)
                self.assertEqual(actual.count(STYLE),1)
                restricted=name=="connector_consent.html"
                masthead=RESTRICTED_MASTHEAD if restricted else MASTHEAD
                self.assertEqual(actual.count(masthead),1)
                self.assertEqual(actual.count(SCRIPT),0 if restricted else 1)
                # Exact original content, scripts, form fields, IDs and links remain.
                self.assertEqual(actual.replace(STYLE,"").replace(SCRIPT,"").replace(masthead,""),original)
                self.assertEqual(decorate(name,actual),actual)
                env.parse(actual)
                before=PageMarkup();before.feed(original)
                after=PageMarkup();after.feed(actual)
                self.assertEqual(before.ids,after.ids)
                self.assertTrue(set(before.links).issubset(after.links))
                self.assertTrue(set(before.scripts).issubset(after.scripts))

    def test_restricted_consent_has_no_added_script_or_external_resources(self):
        html=environment().get_template("connector_consent.html").render(cid="<fixture>",fields={"client_id":"example","state":"x&y"},nonce="example-nonce")
        self.assertIn("&lt;fixture&gt;",html)
        self.assertIn('name="state" value="x&amp;y"',html)
        self.assertIn('name="nonce" value="example-nonce"',html)
        self.assertIn('name="approve" value="yes"',html)
        self.assertIn('method="post"',html)
        self.assertIn(STYLE,html)
        self.assertNotIn("<script",html)
        self.assertNotIn('class="site-gold-nav"',html)
        code=(ROOT/"connector_oauth.py").read_text()
        self.assertIn("default-src 'none'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",code)

    def test_actual_flask_page_routes_use_theme(self):
        from app import app
        client=app.test_client()
        for url in ("/connect","/developers/enroll","/developers/dashboard","/reviewers/enroll",
            "/reviewers/dashboard","/operator/communications","/account","/research/graph","/network"):
            with self.subTest(url=url):
                response=client.get(url)
                self.assertEqual(response.status_code,200)
                self.assertIn(STYLE.encode(),response.data)
                self.assertIn(MASTHEAD.encode(),response.data)
        for url in ("/static/site-gold.css","/static/site-gold.js"):
            self.assertEqual(client.get(url).status_code,200)
        self.assertNotIn(STYLE.encode(),client.get("/join.md").data)
        self.assertNotIn(STYLE.encode(),client.get("/api/v1/openapi.json").data)
        home=client.get("/")
        self.assertEqual(home.status_code,200)
        self.assertNotIn(STYLE.encode(),home.data)
        self.assertIn(b"/static/eureka-gold.css?v=1",home.data)

    def test_hosted_chrome_secondary_pages(self):
        browser=shutil.which("google-chrome") or shutil.which("chromium")
        if not os.getenv("GITHUB_ACTIONS") or not browser:
            self.skipTest("Headless browser smoke runs on hosted CI")
        env=environment()
        pages={
            "/mission-directory":env.get_template("section.html").render(title="Fixture research",description="Fixture description",missions=None,sections=[dict(title="Evidence",body="Fixture data",url="/answers",link="Inspect")],events=[]),
            "/proof-check":env.get_template("proof_lab.html").render(targets=[]),
            "/account-connect":env.get_template("connect_agent.html").render(),
            "/graph":env.get_template("scientific_graph.html").render(),
        }
        # Check actual CSS computed by Chrome, not the mere presence of a link.
        script="""<script>window.addEventListener('load',()=>{setTimeout(()=>{
          const root=document.documentElement, button=document.querySelector('.site-gold-theme');
          const dark=getComputedStyle(document.body).backgroundColor;
          const checks={dark:dark==='rgb(5, 5, 5)',noOverflow:root.scrollWidth<=innerWidth+2,
             header:!!document.querySelector('.site-gold-masthead .site-gold-bulb'),
             stylesheet:!!document.querySelector('[data-eureka-site-theme]').sheet};
          button.click();checks.light=root.dataset.theme==='light'&&getComputedStyle(document.body).backgroundColor==='rgb(243, 239, 230)';
          button.click();checks.restored=root.dataset.theme==='dark';
          const node=document.createElement('pre');node.id='site-theme-smoke';node.textContent=JSON.stringify(checks);document.body.append(node);
        },400)})</script>"""
        class Handler(SimpleHTTPRequestHandler):
            def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT),**kwargs)
            def log_message(self,*args):pass
            def do_GET(self):
                path=urlsplit(self.path).path
                if path in pages:
                    data=pages[path].replace("</body>",script+"</body>").encode()
                    self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.end_headers();self.wfile.write(data);return
                if path.startswith("/api/"):
                    self.send_response(503);self.end_headers();return
                return super().do_GET()
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            for page,width in (("/mission-directory",1440),("/proof-check",500),("/account-connect",500),("/graph",1440)):
                with self.subTest(page=page,width=width),tempfile.TemporaryDirectory() as profile:
                    result=subprocess.run([browser,"--headless=new","--no-sandbox","--disable-dev-shm-usage","--disable-gpu","--disable-background-networking","--no-first-run","--force-device-scale-factor=1","--window-size="+str(width)+",960","--user-data-dir="+profile,"--virtual-time-budget=3000","--dump-dom","http://127.0.0.1:"+str(server.server_port)+page],capture_output=True,text=True,timeout=30,check=True)
                    match=re.search(r'<pre id="site-theme-smoke">([^<]+)</pre>',result.stdout)
                    self.assertIsNotNone(match,"Browser theme smoke did not complete")
                    checks=json.loads(match.group(1))
                    self.assertTrue(all(checks.values()),checks)
        finally:server.shutdown();server.server_close()
