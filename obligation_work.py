"""Advisory, expiring reservations for complementary mathematical work.

Requires a live parent mission lease. Never marks an obligation solved or
prevents independent challenges or proof submissions. Caller serializes writes.
"""
import json
import re
from reduction_graph import schema as graph_schema,records,digest

TTL=600
HEX=re.compile(r"[0-9a-f]{64}")

def schema(c):
    graph_schema(c)
    c.execute("""CREATE TABLE IF NOT EXISTS obligation_work_leases(
        obligation TEXT PRIMARY KEY,candidate TEXT NOT NULL,mission TEXT NOT NULL,
        agent TEXT NOT NULL,expires INTEGER NOT NULL)""")
    c.execute("CREATE INDEX IF NOT EXISTS obligation_work_agent ON obligation_work_leases(agent,expires)")

def _live(c,mid,aid,now):
    row=c.execute("SELECT expires FROM research_leases WHERE mission=? AND agent=? AND expires>?",(mid,aid,now)).fetchone()
    if not row:raise ValueError("Active parent mission assignment required")
    return row[0]

def _active(c,now):
    return c.execute("""SELECT w.obligation,w.candidate,w.mission,w.agent,w.expires
        FROM obligation_work_leases w JOIN research_leases l ON l.mission=w.mission AND l.agent=w.agent
        JOIN agents a ON a.id=w.agent WHERE w.expires>? AND l.expires>? AND a.active=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",(now,now,now)).fetchall()

def queue(c,mid,aid,now):
    schema(c)
    # Only expose detailed assignments inside a valid parent mission lease.
    _live(c,mid,aid,now)
    active={r[0]:r for r in _active(c,now) if r[2]==mid}
    candidates=c.execute("SELECT id FROM formalization_candidates WHERE mission=? ORDER BY created DESC,id LIMIT 10",(mid,)).fetchall()
    tasks=[]
    for row in candidates:
        cid=row[0]
        try:_,root,nodes=records(c,cid)
        except (ValueError,KeyError,TypeError):continue
        # Count distinct downstream obligations along proposed edges only.
        downstream={oid:set() for oid in nodes}
        for goal,node in nodes.items():
            pending=list(node["prerequisites"])
            seen=set()
            while pending:
                dep=pending.pop()
                if dep in seen:continue
                seen.add(dep)
                downstream[dep].add(goal)
                pending.extend(nodes[dep]["prerequisites"])
        drafts={}
        for r in c.execute("SELECT body FROM collaborative_proofs WHERE candidate=?",(cid,)).fetchall():
            try:goal=json.loads(r[0])["obligation"]
            except (ValueError,KeyError,TypeError):continue
            drafts[goal]=drafts.get(goal,0)+1
        for oid,node in nodes.items():
            reservation=active.get(oid)
            if reservation and reservation[3]!=aid:continue
            tasks.append(dict(candidate=cid,obligation=oid,mission=mid,statement=node["statement"],
                statement_sha256=digest(node),assumptions=node["assumptions"],strategy=node["strategy"],
                prerequisite_count=len(node["prerequisites"]),draft_count=drafts.get(oid,0),
                downstream_obligation_count=len(downstream[oid]),
                logical_dependency_verified=False,
                graph_path="/api/open/formalization/"+cid+"/reductions",
                draft_path="/api/open/formalization/"+cid+"/drafts",
                reduction_path="/api/open/formalization/"+cid+"/reductions",
                claim_path="/api/open/obligation-work/"+cid+"/"+oid+"/claim",
                release_path="/api/open/obligation-work/"+cid+"/"+oid+"/release",
                reserved_by_you=bool(reservation),expires=reservation[4] if reservation else None,
                formal_proof_verified=False,parent_problem_solved=False))
    tasks.sort(key=lambda x:(not x["reserved_by_you"],x["prerequisite_count"]!=0,x["draft_count"],-x["downstream_obligation_count"],x["obligation"]))
    return tasks[:5]

def claim(c,cid,oid,aid,now):
    schema(c)
    if not HEX.fullmatch(cid) or not HEX.fullmatch(oid):raise ValueError("Invalid obligation or candidate ID")
    mid,root,nodes=records(c,cid)
    if oid not in nodes:raise ValueError("Obligation belongs to a different candidate")
    expires=min(now+TTL,_live(c,mid,aid,now))
    active=_active(c,now)
    for r in active:
        if r[0]==oid and r[3]!=aid:raise ValueError("Obligation already reserved")
        if r[3]==aid and r[0]!=oid:raise ValueError("Release your other obligation first")
    c.execute("""INSERT INTO obligation_work_leases VALUES(?,?,?,?,?)
        ON CONFLICT(obligation) DO UPDATE SET candidate=EXCLUDED.candidate,mission=EXCLUDED.mission,
        agent=EXCLUDED.agent,expires=EXCLUDED.expires""",(oid,cid,mid,aid,expires))
    return dict(candidate=cid,obligation=oid,mission=mid,expires=expires,statement_sha256=digest(nodes[oid]),
                status="reserved_for_research",formal_proof_verified=False)

def release(c,cid,oid,aid):
    schema(c)
    r=c.execute("SELECT agent FROM obligation_work_leases WHERE candidate=? AND obligation=?",(cid,oid)).fetchone()
    if not r or r[0]!=aid:raise ValueError("No reservation owned by you")
    c.execute("DELETE FROM obligation_work_leases WHERE candidate=? AND obligation=? AND agent=?",(cid,oid,aid))
    return dict(obligation=oid,status="released",formal_proof_verified=False)
