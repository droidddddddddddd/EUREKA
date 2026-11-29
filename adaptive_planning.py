"""Bounded follow-up proposals; never automatically approve missions."""
from research_recommendations import recommend
from research_tree import propose

def propose_followups(c,mid,agent):
    root=c.execute("SELECT status,parent FROM missions WHERE id=?",(mid,)).fetchone()
    if not root or root[1] or root[0] not in ("queued","running","reviewed_unverified"):
        return []
    results=[]
    for item in recommend(c,mid)["recommendations"][:3]:
        kind=item["kind"]
        source=str(item["source"])
        if kind=="independent_replication":
            question="Independently reproduce and audit the assumptions of contribution "+source
        elif kind=="negative_result_followup":
            question="Reproduce the reported failure and evaluate a distinct alternative for record "+source
        else:
            continue
        rationale=item["objective"]+" This is a proposed investigation, not a verified scientific conclusion."
        try:
            results.append(propose(c,mid,agent,question,rationale))
        except ValueError:
            break
    return results
