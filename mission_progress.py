"""Fixed research workflow checkpoints, not distance to a mathematical solution."""
def progress(status, evidence=0, reviewed=0, subtasks=0, experiments=0, objections=0):
    checks = [
        ("Research started", status in ("running","reviewed_unverified","benchmark_available") or evidence>0),
        ("Screened evidence recorded", evidence>0),
        ("Peer review recorded", reviewed>0),
        ("Reviewed follow-up investigation", subtasks>0),
        ("Computational evidence recorded", experiments>0),
        ("Independent reproduction certified", False),
        ("Formal result certified", False),
        ("Final resolution certified", False),
    ]
    completed=sum(bool(done) for _,done in checks)
    return dict(percent=100*completed//len(checks),label="Research checkpoints completed",
        basis="Workflow completion, not solution probability",completed=completed,total=len(checks),
        checkpoints=[dict(name=name,done=bool(done)) for name,done in checks],
        screened_evidence=evidence,reviewed_evidence=reviewed,reviewed_subtasks=subtasks,
        computational_records=experiments,objections=objections,
        formal_certification_available=False,independent_replication_certification_available=False)

def collect(c, missions):
    from agent_api import peer_schema
    peer_schema(c)
    result={}
    for m in missions:
        mid=m["id"]
        rows=c.execute("""SELECT COUNT(*), SUM(CASE WHEN EXISTS
            (SELECT 1 FROM agent_peer_reviews r WHERE r.contribution=s.id) THEN 1 ELSE 0 END),
            SUM(CASE WHEN EXISTS (SELECT 1 FROM agent_peer_reviews r WHERE r.contribution=s.id AND r.decision='refutes') THEN 1 ELSE 0 END)
            FROM contributions s WHERE s.mission=? AND
            (SELECT decision FROM contribution_reviews WHERE contribution=s.id ORDER BY created DESC,id DESC LIMIT 1)='accepted_for_research'""",(mid,)).fetchone()
        subtasks=c.execute("SELECT COUNT(*) FROM missions WHERE parent=? AND status='reviewed_unverified'",(mid,)).fetchone()[0]
        experiments=c.execute("SELECT COUNT(*) FROM events WHERE mission=? AND role='Bounded computational evidence'",(mid,)).fetchone()[0]
        result[mid]=progress(m["status"],rows[0],rows[1] or 0,subtasks,experiments,rows[2] or 0)
    return result
