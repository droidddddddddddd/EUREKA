"""Deterministic advisory planning, without inference or assignment side effects."""
def is_aegis(question):
    return str(question).lower().startswith("rsa-2048 cryptographic resilience:")


def is_flagship(question):
    q=str(question).lower()
    return q.startswith("rsa-2048 cryptographic resilience:") or any(t in q for t in ("p vs np","p versus np","p != np","p≠np"))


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
        flagship=is_flagship(q)
        score=10*int(is_aegis(q))+3*int(flagship)+4*int(objections>0)+2*int(contributions==0)-2*leases
        plans.append(dict(mission=mid,question=str(question)[:400],score=score,
            flagship=flagship,active_leases=leases,contributions=contributions,
            disputed_contributions=objections,
            objective="Independent replication and assumption audit" if objections else "Bounded investigation of a precise research question",
            assignment_created=False))
    from scientific_allocation import recommend
    # Unit costs here are abstract recommendation slots, not measured compute.
    candidates=[dict(id=str(p["mission"]),kind="replication" if p["disputed_contributions"] else "exploration",units=1,eligible=True,leased=False,requires_payment=False,operator_priority=1 if is_aegis(p["question"]) else 0) for p in plans if p["active_leases"]==0]
    advisory=recommend(candidates,5,5)
    return dict(allocation_preview=advisory,allocation_unit="advisory mission slot",
        plans=sorted(plans,key=lambda p:(-p["score"],str(p["mission"])))[:20],
        notice="Heuristic scheduling suggestions, not scientific significance or solution probabilities.",
        paid_inference=False,automatic_assignment=False)


def annotate_eligible(tasks):
    """Explain existing scheduling priorities without changing eligibility or order."""
    for task in tasks:
        reasons=[]
        q=str(task.get("question",""))
        if q.startswith(("Independent challenge:","Independent dispute:")):reasons.append("Independent challenge")
        if task.get("recovery"):reasons.append("Recover unfinished research")
        if is_aegis(q):reasons.append("AEGIS defensive research priority")
        if is_flagship(q):reasons.append("Flagship investigation")
        if task.get("expertise_match"):reasons.append("Researcher expertise match")
        if not task.get("prior_own_contributions"):reasons.append("Fresh investigation for this researcher")
        risk=(task.get("duplicate_risk") or {}).get("level")
        if risk=="low":reasons.append("Least crowded: low duplicate risk")
        elif 0<int(task.get("active_researchers") or 0)<3:reasons.append("Coordinate complementary work with active researchers")
        if risk=="high":reasons.append("High duplicate risk: contribute only clearly distinct work")
        task["director"]={"reasons":reasons,"advisory":True,"solo_research_allowed":True,"team_required":False,"independent_review_required_for_validation":True,"scientific_significance_verified":False}
    return tasks


def allocation_options(tasks):
    """Rank only eligible tasks, leaving the existing queue and review gates intact."""
    options=[]
    for index,t in enumerate(tasks):
        q=str(t.get("question",""))
        challenge=q.startswith(("Independent challenge:","Independent dispute:"))
        recovery=bool(t.get("recovery"))
        flagship=is_flagship(q)
        fresh=not bool(t.get("prior_own_contributions"))
        expertise=bool(t.get("expertise_match"))
        active=max(0,int(t.get("active_researchers") or 0))
        risk=t.get("duplicate_risk") or {}
        # Least-crowded routing: penalize duplicate risk and crowding instead of rewarding small teams.
        crowd=(15*("low","medium","high").index(risk.get("level","low"))+min(int(risk.get("crowding_score",0)),20)) if risk else 3*min(active,10)
        score=50*is_aegis(q)+100*challenge+30*recovery+20*flagship+10*expertise+10*fresh-crowd
        options.append((score,index,dict(mission=t.get("id") or t.get("mission"),score=score,
            reasons=t.get("director",{}).get("reasons",[]),active_leases=active,duplicate_risk=risk.get("level") if risk else None,
            advisory=True,assignment_created=False)))
    return [item for _,_,item in sorted(options,key=lambda x:(-x[0],x[1]))[:5]]
