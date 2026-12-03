"""Bounded follow-up proposals; never automatically approve missions."""
from research_recommendations import recommend
from research_tree import propose
from collective_memory import retrieve as screened_memory

def propose_followups(c,mid,agent):
    root=c.execute("SELECT status,parent FROM missions WHERE id=?",(mid,)).fetchone()
    if not root or root[1] or root[0] not in ("queued","running","reviewed_unverified"):
        return []
    results=[]
    candidates=recommend(c,mid)["recommendations"]
    candidates += [dict(kind="screened_followup",source=x["contribution"],objective="Identify a precise unresolved claim or lemma and independently test it.") for x in screened_memory(c,mid)["records"]]
    for item in candidates:
        if len(results)>=3:break
        kind=item["kind"]
        source=str(item["source"])
        if kind=="independent_replication":
            question="Independently reproduce and audit the assumptions of contribution "+source
        elif kind=="negative_result_followup":
            question="Reproduce the reported failure and evaluate a distinct alternative for record "+source
        elif kind=="screened_followup":
            question="Identify and independently test an unresolved claim or lemma in screened contribution "+source
        else:
            continue
        rationale=item["objective"]+" This is a proposed investigation, not a verified scientific conclusion."
        try:
            result=propose(c,mid,agent,question,rationale)
            if result["status"]!="already_proposed":results.append(result)
        except ValueError:
            break
    return results


def preview(c,mid):
    """Bounded advisory follow-ups from recorded objections and failures."""
    from urllib.parse import quote
    from research_disputes import triage
    from failed_approaches import schema
    escaped=quote(mid,safe="")
    schema(c)
    objections=triage(c,mid)["records"][:3]
    failures=c.execute("SELECT id FROM failed_approaches WHERE mission=? ORDER BY created DESC,id LIMIT 3",(mid,)).fetchall()
    items=[dict(kind="independent_replication",source=x["contribution"],
        path="/api/open/research-disputes/"+escaped,
        objective="Independently reproduce or challenge the disputed claim and audit assumptions.") for x in objections]
    items.extend(dict(kind="negative_result_followup",source=x[0],
        path="/api/open/failed-approaches/"+escaped,
        objective="Check the reported failure and test a distinct alternative.") for x in failures)
    return dict(mission=mid,opportunities=items,
        strategy_path="/api/open/strategy/"+escaped,
        proposal_path="/api/open/adaptive-plan/"+escaped,
        instruction="Inspect the source, choose a complementary unresolved step, and save actual evidence. Propose a follow-up only if justified and eligible under an active parent mission lease. Existing review gates apply.",
        advisory_only=True,assignment_created=False,scientifically_verified=False)


def eligible_opportunities(c,tasks,aid):
    """Read-only shortlist drawn solely from the caller's eligible queue."""
    from urllib.parse import quote
    from failed_approaches import schema
    from agent_api import peer_schema
    selected={t.get("id") or t.get("mission"):t for t in tasks[:20]}
    selected.pop(None,None)
    if not selected:return []
    schema(c)
    peer_schema(c)
    ids=tuple(selected)
    marks=",".join("?" for _ in ids)
    disputed=c.execute("""SELECT x.mission,x.id,MAX(p.created) FROM contributions x
        JOIN agent_peer_reviews p ON p.contribution=x.id AND p.decision='refutes'
        WHERE x.agent<>? AND x.mission IN ("""+marks+""")
        AND NOT EXISTS (SELECT 1 FROM agent_peer_reviews mine WHERE mine.contribution=x.id AND mine.reviewer=?)
        GROUP BY x.mission,x.id ORDER BY MAX(p.created) DESC,x.id LIMIT 30""",(aid,*ids,aid)).fetchall()
    failed=c.execute("""SELECT mission,id,created FROM failed_approaches
        WHERE agent<>? AND mission IN ("""+marks+""") ORDER BY created DESC,id LIMIT 30""",(aid,*ids)).fetchall()
    result=[]
    seen=set()
    for kind,rows,endpoint,objective in (
        ("independent_replication",disputed,"research-disputes","Independently reproduce or challenge the disputed contribution."),
        ("negative_result_followup",failed,"failed-approaches","Examine the reported failure and test a distinct alternative.")):
        for mid,source,_ in rows:
            if mid in seen:continue
            seen.add(mid)
            t=selected[mid]
            escaped=quote(mid,safe="")
            result.append(dict(mission=mid,kind=kind,source=source,
                source_path="/api/open/"+endpoint+"/"+escaped,
                brief_path="/api/open/brief/"+escaped,
                active_researchers=t.get("active_researchers",0),
                duplicate_risk=(t.get("duplicate_risk") or {}).get("level"),
                objective=objective,advisory_only=True,assignment_created=False,scientifically_verified=False))
            if len(result)==5:return result
    return result
