"""Read-only lookup of pinned external proof metadata, not proof certification."""
import json,re
from pathlib import Path
from functools import lru_cache
INDEX=Path(__file__).resolve().parent/"external/lefttosolve/erdos-proof-index.json"
@lru_cache(maxsize=1)
def load():
    return json.loads(INDEX.read_text(encoding="utf-8"))
def lookup(number,limit=20):
    if isinstance(number,bool) or not isinstance(number,int) or not 1<=number<=100000:raise ValueError("Invalid Erdos problem number")
    if not isinstance(limit,int) or not 1<=limit<=50:raise ValueError("Invalid limit")
    data=load()
    prefix="proofs/Erdos"+str(number)+"."
    rows=[r for r in data["entries"] if r["path"].startswith(prefix)]
    return dict(problem=number,total=len(rows),origin="external",local_replay_verified=False,prize_eligibility_verified=False,entries=[dict(r,source_url=data["source"]+"/blob/"+data["revision"]+"/"+r["path"]) for r in rows[:limit]])

@lru_cache(maxsize=1)
def inventory():
    data=load()
    rows=list(data["entries"])
    for p in sorted(INDEX.parent.glob("proof-index-*.json")):
        shard=json.loads(p.read_text(encoding="utf-8"))
        if shard["revision"]!=data["revision"] or shard["source"]!=data["source"]:raise ValueError("Mixed source snapshots")
        rows.extend(shard["entries"])
    unique={r["path"]:r for r in rows}
    return data,unique

def search(query,limit=20):
    if not isinstance(query,str) or not 2<=len(query.strip())<=100:raise ValueError("Invalid query")
    if not isinstance(limit,int) or not 1<=limit<=50:raise ValueError("Invalid limit")
    data,rows=inventory()
    terms=re.findall(r"[a-z0-9]+",query.lower())
    if not terms:raise ValueError("Invalid query")
    matches=[r for p,r in rows.items() if all(t in p.lower() for t in terms)]
    return dict(total=len(matches),origin="external",local_replay_verified=False,entries=[dict(r,source_url=data["source"]+"/blob/"+data["revision"]+"/"+r["path"]) for r in matches[:limit]])
