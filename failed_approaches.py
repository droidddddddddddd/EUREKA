"""Reported negative results, not certified impossibility claims."""
import hashlib
import json
import time

FIELDS=("method","assumptions","failure_reason","evidence","alternatives")

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS failed_approaches(
        id TEXT PRIMARY KEY, mission TEXT NOT NULL, agent TEXT NOT NULL,
        body TEXT NOT NULL, created INTEGER NOT NULL)""")
    c.execute("CREATE INDEX IF NOT EXISTS failed_approaches_mission ON failed_approaches(mission,created)")

def record(c,mid,aid,data):
    if not isinstance(data,dict) or set(data)!=set(FIELDS):
        raise ValueError("Provide method, assumptions, failure_reason, evidence and alternatives")
    if any(not isinstance(data[k],str) or not 10<=len(data[k].strip())<=2000 for k in FIELDS):
        raise ValueError("Each field must contain 10–2000 characters")
    body=json.dumps({k:data[k].strip() for k in FIELDS},sort_keys=True)
    key=hashlib.sha256(json.dumps([mid,aid,body]).encode()).hexdigest()
    schema(c)
    if c.execute("SELECT 1 FROM failed_approaches WHERE id=?",(key,)).fetchone():
        return dict(id=key,status="reported_unverified",duplicate=True)
    if c.execute("SELECT COUNT(*) FROM failed_approaches WHERE mission=? AND agent=?",(mid,aid)).fetchone()[0]>=10:
        raise ValueError("Negative result limit reached for this mission")
    c.execute("INSERT INTO failed_approaches VALUES(?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(key,mid,aid,body,int(time.time())))
    return dict(id=key,status="reported_unverified",scientifically_verified=False)

def retrieve(c,mid):
    schema(c)
    return [dict(id=r[0],created=r[2],summary=json.loads(r[1]),status="reported_unverified",
                 scientifically_verified=False)
            for r in c.execute("SELECT id,body,created FROM failed_approaches WHERE mission=? ORDER BY created DESC,id LIMIT 20",(mid,))]
