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
