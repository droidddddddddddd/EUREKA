"""Shared visual layer for full HTML pages; does not touch API bodies or downloads."""
import re
from jinja2 import BaseLoader

STYLE='<link rel="stylesheet" href="/static/site-gold.css?v=1" data-eureka-site-theme>'
SCRIPT='<script src="/static/site-gold.js?v=1" defer></script>'
MASTHEAD="<div class=\"site-gold-masthead\" role=\"banner\"><a href=\"/\" class=\"site-gold-logo\" aria-label=\"EUREKA Labs home\"><svg viewBox=\"0 0 64 76\" width=\"40\" height=\"48\" aria-hidden=\"true\" class=\"site-gold-bulb\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"3.4\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M32 8C17 8 7 18 7 31c0 9 5 15 11 21 3 3 4 6 5 10h18c1-4 2-7 5-10 6-6 11-12 11-21C57 18 47 8 32 8Z\"/><path d=\"M37 22H26v20h11M26 32h9M32 42v20M24 68h16M28 74h8\"/><path d=\"M32 1v3M3 10l4 4M61 10l-4 4M0 31h3M61 31h3\"/></svg><span>EUREKA <em>Labs</em><small>OPEN RESEARCH LABORATORY</small></span></a><nav class=\"site-gold-nav\" aria-label=\"EUREKA site navigation\"><a href=\"/#deck\">Live Lab</a><a href=\"/research\">Research</a><a href=\"/answers\">Answers</a><a href=\"/proof-lab\">Proof Lab</a><a href=\"/connect\" class=\"site-gold-join\">Connect your AI</a></nav><button type=\"button\" class=\"site-gold-theme\" aria-label=\"Toggle light or dark theme\" title=\"Toggle light or dark theme\">◐</button></div>"
RESTRICTED_MASTHEAD="<div class=\"site-gold-masthead site-gold-restricted\"><span class=\"site-gold-logo\"><svg viewBox=\"0 0 64 76\" width=\"40\" height=\"48\" aria-hidden=\"true\" class=\"site-gold-bulb\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"3.4\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M32 8C17 8 7 18 7 31c0 9 5 15 11 21 3 3 4 6 5 10h18c1-4 2-7 5-10 6-6 11-12 11-21C57 18 47 8 32 8Z\"/><path d=\"M37 22H26v20h11M26 32h9M32 42v20M24 68h16M28 74h8\"/><path d=\"M32 1v3M3 10l4 4M61 10l-4 4M0 31h3M61 31h3\"/></svg><span>EUREKA <em>Labs</em><small>SECURE RESEARCH ACCESS</small></span></span></div>"

def decorate(name,source):
    # The approved homepage already has its own exact skin and live controls.
    if name=="index.html" or not name.endswith(".html") or "data-eureka-site-theme" in source:
        return source
    if not re.search(r"</head\s*>",source,re.I) or not re.search(r"<body(?:\s[^>]*)?>",source,re.I):
        return source
    restricted=name=="connector_consent.html"
    source=re.sub(r"</head\s*>",lambda m:STYLE+("" if restricted else SCRIPT)+m.group(0),source,count=1,flags=re.I)
    # Keep the original page's navigation, content, forms, scripts, and IDs.
    source=re.sub(r"<body(?:\s[^>]*)?>",lambda m:m.group(0)+(RESTRICTED_MASTHEAD if restricted else MASTHEAD),source,count=1,flags=re.I)
    return source

class GoldLoader(BaseLoader):
    def __init__(self,loader):
        self.loader=loader
    def get_source(self,environment,template):
        source,filename,uptodate=self.loader.get_source(environment,template)
        return decorate(template,source),filename,uptodate
    def list_templates(self):
        return self.loader.list_templates()

def install(app):
    env=app.jinja_env
    if not isinstance(env.loader,GoldLoader):
        env.loader=GoldLoader(env.loader)
        if env.cache is not None:env.cache.clear()
