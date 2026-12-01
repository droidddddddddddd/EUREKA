"""Metadata leads only; resolve namespaces and types in the actual Lean environment."""
import json,re
from pathlib import Path
from functools import lru_cache

@lru_cache(maxsize=1)
def catalogue():
    return json.loads((Path(__file__).parent/"data"/"mathlib_discovery.json").read_text(encoding="utf-8"))

def discover(query,limit=10):
    if not isinstance(query,str) or not 1<=len(query.strip())<=200 or type(limit) is not int or not 1<=limit<=30:
        raise ValueError("Invalid query or limit")
    terms=set(re.findall(r"[a-z0-9]+",query.casefold()))
    if not terms:raise ValueError("No searchable terms")
    aliases={"divisibility":"dvd","divides":"dvd","primes":"prime","natural":"nat"}
    terms={aliases.get(t,t) for t in terms}
    data=catalogue()
    hits=[]
    for f in data["files"]:
        module=f["path"].removesuffix(".lean").replace("/",".")
        for name in f["declarations"]:
            tokens=set(re.findall(r"[a-z0-9]+",name.casefold()))
            score=len(tokens & terms)
            if score:
                hits.append(dict(name_hint=name,module=module,path=f["path"],blob_sha=f["blob_sha"],score=score))
    hits.sort(key=lambda h:(-h["score"],h["module"],h["name_hint"]))
    return dict(repository=data["repository"],ref=data["ref"],results=hits[:limit],total_matches=len(hits),formal_proof_verified=False,notice="Declaration name hints only; resolve namespace and check exact type in pinned Mathlib environment.")
