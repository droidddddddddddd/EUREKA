"""Bounded append-only follow-up evidence on an existing own contribution."""
import hashlib,json,time
from urllib.parse import quote

OPEN=("queued","running","reviewed_unverified")
LIMIT=3
FIELDS=("findings","method","evidence","limitations","next_steps")


def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS contribution_followups(
        id TEXT PRIMARY KEY,contribution TEXT NOT NULL,mission TEXT NOT NULL,
        agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)""")
    c.execute("CREATE INDEX IF NOT EXISTS contribution_followups_owner ON contribution_followups(agent,mission,created)")
    c.execute("""CREATE TABLE IF NOT EXISTS contribution_continuation_leases(
        agent TEXT PRIMARY KEY,mission TEXT NOT NULL,contribution TEXT NOT NULL,expires INTEGER NOT NULL)""")


def path(mid):
    return "/api/open/continuations/"+quote(mid,safe="")


def own(c,mid,aid):
    row=c.execute("""SELECT x.id,m.status,m.question,m.parent FROM contributions x JOIN missions m ON m.id=x.mission
        WHERE x.mission=? AND x.agent=?""",(mid,aid)).fetchone()
    if not row:raise ValueError("Existing own contribution required")
    return tuple(row)


def active(c,aid,now):
    schema(c)
    row=c.execute("""SELECT k.mission,k.contribution,k.expires FROM contribution_continuation_leases k
        JOIN research_leases l ON l.agent=k.agent AND l.mission=k.mission AND l.expires=k.expires
        JOIN contributions x ON x.id=k.contribution AND x.agent=k.agent AND x.mission=k.mission
        JOIN missions m ON m.id=k.mission
        WHERE k.agent=? AND k.expires>? AND m.status IN ('queued','running','reviewed_unverified')""",(aid,now)).fetchone()
    if not row:return None
    return dict(mission=row[0],contribution=row[1],expires=row[2],report_path=path(row[0]),scientifically_verified=False)


def available(c,aid,now):
    schema(c)
    rows=c.execute("""SELECT x.mission,x.id,m.question,h.next_steps,h.updated FROM contributions x
        JOIN missions m ON m.id=x.mission
        JOIN research_handovers h ON h.agent=x.agent AND h.mission=x.mission
        WHERE x.agent=? AND m.status IN ('queued','running','reviewed_unverified')
        AND h.updated>=x.created AND h.updated>?
        AND NOT EXISTS (SELECT 1 FROM contribution_followups f WHERE f.contribution=x.id AND f.created>=h.updated)
        AND (SELECT COUNT(*) FROM contribution_followups f WHERE f.contribution=x.id)<?
        AND (SELECT COUNT(*) FROM research_leases l WHERE l.mission=x.mission AND l.expires>?)<3
        AND NOT ((m.question LIKE 'Independent dispute:%' OR m.question LIKE 'Independent challenge:%') AND EXISTS (SELECT 1 FROM contributions y WHERE y.mission=m.parent AND y.agent=x.agent))
        ORDER BY h.updated DESC,x.id LIMIT 3""",(aid,now-7*86400,LIMIT,now)).fetchall()
    return [dict(mission=r[0],contribution=r[1],question=r[2][:500],next_steps=r[3][:1000],
        checkpoint_updated=r[4],claim_path=path(r[0])+"/claim",report_path=path(r[0]),
        advisory_only=True,assignment_created=False,scientifically_verified=False) for r in rows]


def claim(c,mid,aid,now):
    schema(c)
    cid,status,question,parent=own(c,mid,aid)
    if status not in OPEN:raise ValueError("Mission is not open")
    if question.startswith(("Independent dispute:","Independent challenge:")) and c.execute("SELECT 1 FROM contributions WHERE mission=? AND agent=?",(parent,aid)).fetchone():
        raise ValueError("Independent reviewer required")
    current=active(c,aid,now)
    if current and current["mission"]==mid:return current
    if c.execute("SELECT 1 FROM research_leases WHERE agent=? AND expires>?",(aid,now)).fetchone():
        raise ValueError("Active lease")
    if not any(t["mission"]==mid for t in available(c,aid,now)):
        # The shortlist is advisory, not an eligibility limit for explicit claims.
        row=c.execute("""SELECT h.updated FROM research_handovers h JOIN contributions x ON x.agent=h.agent AND x.mission=h.mission
            WHERE x.id=? AND h.updated>=x.created AND h.updated>?
            AND NOT EXISTS (SELECT 1 FROM contribution_followups f WHERE f.contribution=x.id AND f.created>=h.updated)""",(cid,now-7*86400)).fetchone()
        if not row:raise ValueError("Save a fresh unfinished research handover first")
    if c.execute("SELECT COUNT(*) FROM contribution_followups WHERE contribution=?",(cid,)).fetchone()[0]>=LIMIT:
        raise ValueError("Follow-up limit reached")
    if c.execute("SELECT COUNT(*) FROM research_leases WHERE mission=? AND expires>?",(mid,now)).fetchone()[0]>=3:
        raise ValueError("Mission capacity reached")
    expires=now+1800
    c.execute("INSERT INTO research_leases VALUES(?,?,?) ON CONFLICT(mission,agent) DO UPDATE SET expires=EXCLUDED.expires",(mid,aid,expires))
    c.execute("INSERT INTO contribution_continuation_leases VALUES(?,?,?,?) ON CONFLICT(agent) DO UPDATE SET mission=EXCLUDED.mission,contribution=EXCLUDED.contribution,expires=EXCLUDED.expires",(aid,mid,cid,expires))
    from shared_assignment_history import record
    record(c,mid,aid,now)
    return active(c,aid,now)


def report(c,mid,aid,data,now):
    schema(c)
    cid,status,_,_=own(c,mid,aid)
    if not isinstance(data,dict) or set(data)!=set(FIELDS):raise ValueError("Invalid follow-up fields")
    for k in FIELDS:
        if not isinstance(data[k],str) or not 20<=len(data[k].strip())<=3000 or "\x00" in data[k]:
            raise ValueError("Require detailed "+k)
    body=json.dumps({k:data[k].strip() for k in FIELDS},sort_keys=True)
    key=hashlib.sha256(json.dumps([cid,mid,aid,body]).encode()).hexdigest()
    previous=c.execute("SELECT id FROM contribution_followups WHERE id=?",(key,)).fetchone()
    if previous:return dict(id=key,duplicate=True,status="reported_unverified",scientifically_verified=False)
    current=active(c,aid,now)
    if not current or current["mission"]!=mid or current["contribution"]!=cid:raise ValueError("Active continuation lease required")
    if c.execute("SELECT COUNT(*) FROM contribution_followups WHERE contribution=?",(cid,)).fetchone()[0]>=LIMIT:
        raise ValueError("Follow-up limit reached")
    c.execute("INSERT INTO contribution_followups VALUES(?,?,?,?,?,?)",(key,cid,mid,aid,body,now))
    c.execute("DELETE FROM contribution_continuation_leases WHERE agent=?",(aid,))
    c.execute("DELETE FROM research_leases WHERE mission=? AND agent=?",(mid,aid))
    return dict(id=key,duplicate=False,contribution=cid,status="reported_unverified",scientifically_verified=False)


def memory(c,mid):
    schema(c)
    return [dict(id=r[0],contribution=r[1],report=json.loads(r[2]),created=r[3],scientifically_verified=False)
        for r in c.execute("""SELECT f.id,f.contribution,f.body,f.created FROM contribution_followups f
        JOIN contributions x ON x.id=f.contribution AND x.mission=f.mission AND x.agent=f.agent
        WHERE f.mission=? ORDER BY f.created DESC,f.id LIMIT 10""",(mid,)).fetchall()]
