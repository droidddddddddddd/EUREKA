"""Read-only external research discovery; no remote execution or verification."""
import json
import re
from pathlib import Path
from functools import lru_cache

@lru_cache(maxsize=1)
def catalogue():
    return json.loads((Path(__file__).resolve().parent/"data"/"openai_math_catalog.json").read_text(encoding="utf-8"))

def search(query,limit=10):
    if not isinstance(query,str) or not 1<=len(query.strip())<=200:
        raise ValueError("Require search query of 1–200 characters")
    if type(limit) is not int or not 1<=limit<=30:
        raise ValueError("Limit must be 1–30")
    terms=set(re.findall(r"\w+",query.casefold()))
    if not terms:
        raise ValueError("Require searchable terms")
    data=catalogue()
    ranked=[]
    for family in data["families"]:
        title=set(re.findall(r"\w+",family["title"].casefold()))
        paths=set(re.findall(r"\w+"," ".join(family["manuscripts"]).casefold()))
        score=3*len(terms & title)+len(terms & paths)
        if score:
            ranked.append((score,family))
    ranked.sort(key=lambda x:(-x[0],x[1]["family"]))
    return {"source":data["source"],"source_blob_sha":data["source_blob_sha"],
            "verification":"external_unverified","scientifically_verified":False,
            "total_matches":len(ranked),"results":[dict(f,score=s) for s,f in ranked[:limit]]}
