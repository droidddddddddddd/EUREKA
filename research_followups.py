"""Bounded follow-up proposals from recorded computational evidence."""
import json
QUESTION="Collatz refinement: Test unresolved 12-step residue classes by extending the shortcut map to 16 steps; quantify remaining unresolved subclasses without claiming a proof."
def propose(question,result):
    if question.startswith("Collatz conjecture:") and result.get("steps")==12 and result.get("unresolved_classes",0)>0:
        return QUESTION
    return None
def catalog_proposals(question,result):
    if not question.startswith("Astronomy catalog screening:") or result.get("experiment")!="Published exoplanet catalog screening":return []
    import math,re
    candidates=[]
    for flag in result.get("flags",[]):
        if not isinstance(flag,dict):continue
        name,key,z=flag.get("planet"),flag.get("parameter"),flag.get("robust_z")
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9 .+_()-]{1,100}",name):continue
        if key not in ("pl_orbper","pl_rade") or type(z) not in (float,int) or not math.isfinite(z) or abs(z)<3.5:continue
        parameter={"pl_orbper":"orbital period","pl_rade":"planetary radius"}[key]
        candidates.append((abs(z),f"Astronomy anomaly review: {name} — {parameter}. Check the parent catalog evidence, published uncertainties, selection effects and prior literature; distinguish known extreme values from unexplained observations."))
    return list(dict.fromkeys(q for _,q in sorted(candidates,reverse=True)))[:3]

def reviewed_proposals(question, contribution_id, body):
    """A reviewed report is a lead, never proof."""
    import re
    if not re.fullmatch(r"[A-Za-z0-9-]{1,100}", contribution_id):
        return []
    if not isinstance(body,dict) or any(not isinstance(body.get(k),str) or not body[k].strip() for k in ("hypothesis","limitations")):
        return []
    if question.startswith(("Benchmark:","Dot product mission:","Independent challenge:")):
        return []
    return [f"Independent challenge: contribution {contribution_id}. For the parent mission, examine the hypothesis and limitations, identify one falsifiable claim, and specify a reproducible counterexample search or replication protocol. Do not claim a completed experiment without evidence."]

def seed_followups(connect,submit):
    with connect() as c:
        rows=list(c.execute("SELECT m.id,m.question,e.body FROM missions m JOIN events e ON e.mission=m.id WHERE e.role='Bounded computational evidence' ORDER BY e.id LIMIT 100"))
        existing={r[0] for r in c.execute("SELECT question FROM missions")}
    for row in rows:
        try:result=json.loads(row[2])
        except (ValueError,TypeError):continue
        if not isinstance(result,dict):continue
        q=propose(row[1],result)
        for candidate in ([q] if q else [])+catalog_proposals(row[1],result):
            if candidate not in existing:
                submit(candidate,row[0])
                existing.add(candidate)
