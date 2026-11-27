import json,re
from collections import defaultdict

def tokens(s):
    return set(re.findall(r"[a-z0-9]+",s.lower()))

def similarity(a,b):
    x,y=tokens(a),tokens(b)
    return len(x&y)/len(x|y) if x|y else 0

def memory(question,missions,events,exclude=None):
    ranked=sorted(((similarity(question,m["question"]),m) for m in missions if m["id"]!=exclude),key=lambda x:x[0],reverse=True)
    out=[]
    for score,m in ranked[:5]:
        if score<0.25:continue
        records=[{"role":e["role"],"body":e["body"][:1500]} for e in events if e["mission"]==m["id"] and e["role"] in ("Skeptic","Breakthrough challenge","Reviewer","Counterexample audit")]
        if records:out.append({"mission":m["id"],"question":m["question"],"records":records[-4:]})
    return out

def watchtower(missions,events,discoveries):
    roles=defaultdict(set)
    for e in events:roles[e["mission"]].add(e["role"])
    active=[d for d in discoveries if d["status"]!="Retracted candidate"]
    return {"active_candidates":len(active),"awaiting_challenge":[d["id"] for d in active if not d["challenge_recorded"]],"interrupted_missions":[m["id"] for m in missions if m["status"]=="interrupted"],"queued_missions":sum(m["status"]=="queued" for m in missions),"formal_proofs_confirmed":0,"note":"Operational indicators only; not scientific confidence scores."}
