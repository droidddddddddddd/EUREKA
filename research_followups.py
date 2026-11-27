"""Bounded follow-up proposals from recorded computational evidence."""
import json
QUESTION="Collatz refinement: Test unresolved 12-step residue classes by extending the shortcut map to 16 steps; quantify remaining unresolved subclasses without claiming a proof."
def propose(question,result):
    if question.startswith("Collatz conjecture:") and result.get("steps")==12 and result.get("unresolved_classes",0)>0:
        return QUESTION
    return None
def seed_followups(connect,submit):
    with connect() as c:
        rows=list(c.execute("SELECT m.id,m.question,e.body FROM missions m JOIN events e ON e.mission=m.id WHERE e.role='Bounded computational evidence' ORDER BY e.id LIMIT 100"))
        existing={r[0] for r in c.execute("SELECT question FROM missions")}
    for row in rows:
        try:result=json.loads(row[2])
        except (ValueError,TypeError):continue
        if not isinstance(result,dict):continue
        q=propose(row[1],result)
        if q and q not in existing:
            submit(q,row[0])
            existing.add(q)
