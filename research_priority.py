"""Transparent operational research priority, not scientific impact prediction."""
import json
def rank(missions,events):
    by={}
    for event in events:by.setdefault(event["mission"],[]).append(event)
    out=[]
    for m in missions:
        if m["status"]!="queued":continue
        records=by.get(m["id"],[])
        roles={e["role"] for e in records}
        score=0; reasons=[]
        if m.get("parent"):
            score+=3;reasons.append("Linked follow-up")
        if "Bounded computational evidence" in roles:
            score+=2;reasons.append("Recorded computational baseline")
        if "Literature" in roles:
            score+=1;reasons.append("Literature screening recorded")
        if "Architect" in roles:
            score+=2;reasons.append("Resume existing analysis")
        for event in records:
            if event["role"]!="Bounded computational evidence":continue
            try:d=json.loads(event["body"])
            except (ValueError,TypeError):continue
            if isinstance(d,dict) and (d.get("counterexamples") or d.get("failures",0)):
                score+=4;reasons.append("Reported exception requires investigation")
                break
        out.append({"id":m["id"],"question":m["question"],"score":score,"reasons":reasons})
    return sorted(out,key=lambda x:-x["score"])
