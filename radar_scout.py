"""Free, operator-run arXiv scout. Retrieved text is untrusted; no mission creation."""
import argparse
import json
import re
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from research_radar import ingest, normalize

NS={"a":"http://www.w3.org/2005/Atom"}
QUERY="(cat:cs.CC OR cat:cs.CR OR cat:math.LO OR cat:math.NT) AND (all:proof OR all:complexity OR all:cryptography)"
LIMIT=20
MAX_BYTES=2_000_000

def parse_feed(raw):
    if len(raw)>MAX_BYTES or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("Unsafe or oversized feed")
    root=ET.fromstring(raw)
    for entry in root.findall("a:entry",NS)[:LIMIT]:
        url=entry.findtext("a:id","",NS)
        match=re.fullmatch(r"https?://arxiv\.org/abs/(.+)",url)
        if not match:continue
        identifier=match.group(1)
        try:normalize("arxiv",identifier)
        except ValueError:continue
        title=" ".join(entry.findtext("a:title","",NS).split())
        abstract=" ".join(entry.findtext("a:summary","",NS).split())
        if title and abstract and len(title)<=1000 and len(abstract)<=20000:
            yield identifier,title,abstract

def priority(title,abstract):
    text=(title+" "+abstract).lower()
    terms=("formal verification","proof assistant","lean","complexity theory","post-quantum","cryptographic resilience","reproducibility","p versus np")
    matches=[t for t in terms if re.search(r"(?<!\w)"+re.escape(t)+r"(?!\w)",text)]
    return {"review_priority":len(matches),"matched_topics":matches,
            "scientific_significance_verified":False}

def fetch():
    url="https://export.arxiv.org/api/query?"+urllib.parse.urlencode(dict(search_query=QUERY,start=0,max_results=LIMIT,sortBy="submittedDate",sortOrder="descending"))
    req=urllib.request.Request(url,headers={"User-Agent":"EUREKA-Labs research metadata scout"})
    with urllib.request.urlopen(req,timeout=20) as response:
        if urllib.parse.urlsplit(response.geturl()).hostname!="export.arxiv.org":
            raise ValueError("Unexpected feed host")
        return response.read(MAX_BYTES+1)

def run(c,raw):
    results=[]
    for identifier,title,abstract in parse_feed(raw):
        result=ingest(c,"arxiv",identifier,title,abstract)
        results.append(dict(result,**priority(title,abstract)))
    return sorted(results,key=lambda x:-x["review_priority"])

if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    from engine import connect
    raw=fetch()
    with connect() as c:
        print(json.dumps(run(c,raw),indent=2))
