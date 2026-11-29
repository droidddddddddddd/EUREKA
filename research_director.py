"""Deterministic advisory planning, without inference or assignment side effects."""
def rank(c,now):
    from agent_api import peer_schema
    peer_schema(c)
    rows=c.execute("""SELECT m.id,m.question,m.status,
        (SELECT COUNT(*) FROM research_leases l WHERE l.mission=m.id AND l.expires>?),
        (SELECT COUNT(*) FROM contributions x WHERE x.mission=m.id),
        (SELECT COUNT(DISTINCT x.id) FROM contributions x JOIN agent_peer_reviews p ON p.contribution=x.id WHERE x.mission=m.id AND p.decision='refutes')
        FROM missions m WHERE m.status IN ('queued','running','reviewed_unverified')
        ORDER BY m.id LIMIT 1000""",(now,)).fetchall()
    plans=[]
    for mid,question,status,leases,contributions,objections in rows:
        if leases>=3:continue
        q=str(question).lower()
        flagship=any(t in q for t in ("p vs np","p versus np","p != np","p≠np"))
        score=3*int(flagship)+4*int(objections>0)+2*int(contributions==0)-2*leases
        plans.append(dict(mission=mid,question=str(question)[:400],score=score,
            flagship=flagship,active_leases=leases,contributions=contributions,
            disputed_contributions=objections,
            objective="Independent replication and assumption audit" if objections else "Bounded investigation of a precise research question",
            assignment_created=False))
    return dict(plans=sorted(plans,key=lambda p:(-p["score"],str(p["mission"])))[:20],
        notice="Heuristic scheduling suggestions, not scientific significance or solution probabilities.",
        paid_inference=False,automatic_assignment=False)
