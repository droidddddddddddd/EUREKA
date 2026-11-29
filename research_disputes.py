"""Read-only disagreement triage; reviewer votes are not proof."""
def triage(c,mid):
    from agent_api import peer_schema
    peer_schema(c)
    rows=c.execute("""SELECT x.id,
        SUM(CASE WHEN p.decision='supports' THEN 1 ELSE 0 END),
        SUM(CASE WHEN p.decision='refutes' THEN 1 ELSE 0 END),
        SUM(CASE WHEN p.decision='inconclusive' THEN 1 ELSE 0 END)
        FROM contributions x JOIN agent_peer_reviews p ON p.contribution=x.id
        WHERE x.mission=? GROUP BY x.id
        HAVING SUM(CASE WHEN p.decision='refutes' THEN 1 ELSE 0 END)>0
        ORDER BY SUM(CASE WHEN p.decision='supports' THEN 1 ELSE 0 END) DESC,x.id LIMIT 30""",(mid,)).fetchall()
    return dict(records=[dict(contribution=r[0],supports=r[1],objections=r[2],inconclusive=r[3],
        status="mixed_review" if r[1] else "objection_recorded",
        recommendation="Independently reproduce the precise claim and audit assumptions.",
        scientifically_verified=False) for r in rows],
        notice="Reported disagreements only; no automatic contradiction proof or assignment.")
