"""Extract candidate reference identifiers; never infer citation validity or novelty."""
import re
from publication_packages import package

DOI=re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+",re.I)
ARXIV=re.compile(r"\barxiv\s*:\s*(\d{4}\.\d{4,5}(?:v\d+)?)\b",re.I)

def references(c,mid,cid):
    p=package(c,mid,cid)
    sources=[("hypothesis.prior_art",p["hypothesis"].get("prior_art",""))]
    for r in p["novelty"].get("reviews",[]):
        sources.append(("novelty:"+r["id"],r["report"].get("references","")))
    found={}
    for source,body in sources:
        if not isinstance(body,str):continue
        for kind,pattern in (("doi",DOI),("arxiv",ARXIV)):
            for match in pattern.finditer(body):
                identifier=(match.group(1) if kind=="arxiv" else match.group(0).rstrip(".,;")).lower()
                if len(identifier)>300:continue
                key=(kind,identifier)
                found.setdefault(key,set()).add(source)
    return dict(evidence_sha256=p["sha256"],references=[dict(kind=k,identifier=v,sources=sorted(found[(k,v)]),status="unverified_identifier") for k,v in sorted(found)[:200]],citation_validation_completed=False,novelty_verified=False,notice="Identifier extraction only; bibliographic existence, relevance and claim support require independent review.")
