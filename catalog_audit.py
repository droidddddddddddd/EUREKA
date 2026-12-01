"""Bibliographic audit queue; never changes scientific mission status."""
import json
import time
from literature_discovery import discover_cached

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS catalog_audits_v1(mission TEXT PRIMARY KEY, checked INTEGER NOT NULL, payload TEXT NOT NULL)")

def audit(mission, query, connector, lookup=discover_cached, clock=time.time):
    # Query must be explicitly selected as public by the caller.
    with connector() as c:
        schema(c)
        if not c.execute("SELECT 1 FROM missions WHERE id=?", (mission,)).fetchone():
            raise ValueError("Unknown mission")
    result=lookup(query)
    leads=result["literature_leads"][:10]
    report={"mission":mission,"checked":int(clock()),"status":"review_required" if leads else "no_leads_returned",
            "literature_leads":leads,"scientifically_verified":False,
            "notice":"Bibliographic search is not evidence of a solution or of continued openness."}
    payload=json.dumps(report)
    if len(payload)>65536:
        raise ValueError("Audit payload too large")
    with connector() as c:
        schema(c)
        c.execute("INSERT INTO catalog_audits_v1 VALUES(?,?,?) ON CONFLICT(mission) DO UPDATE SET checked=EXCLUDED.checked,payload=EXCLUDED.payload",(mission,report["checked"],payload))
    return report

def read_audit(c, mission):
    schema(c)
    row=c.execute("SELECT payload FROM catalog_audits_v1 WHERE mission=?",(mission,)).fetchone()
    return json.loads(row[0]) if row else {"mission":mission,"status":"not_audited","scientifically_verified":False}


def audit_queue(c, now=None, limit=10):
    """Advisory queue, not a claim that a mission is open or solved."""
    schema(c)
    now=int(time.time() if now is None else now)
    limit=max(1,min(20,int(limit)))
    rows=c.execute("""SELECT m.id,m.question,a.checked FROM missions m
        LEFT JOIN catalog_audits_v1 a ON a.mission=m.id
        WHERE m.parent IS NULL AND m.status IN ('queued','running','reviewed_unverified')
        AND (a.checked IS NULL OR a.checked<?)
        ORDER BY CASE WHEN a.checked IS NULL THEN 0 ELSE 1 END,a.checked,m.id LIMIT ?""",
        (now-7*86400,limit)).fetchall()
    return [{"mission":r[0],"question":r[1],"last_checked":r[2],
             "kind":"catalog_literature_review","advisory":True,"scientifically_verified":False} for r in rows]
