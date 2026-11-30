"""Private, operator-attested expertise assessments; not institutional endorsement."""
import json,time,uuid

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS reviewer_credential_events(id TEXT PRIMARY KEY,reviewer TEXT,body TEXT,created INTEGER)")
def record(c,rid,data):
    schema(c)
    if not c.execute("SELECT 1 FROM reviewers WHERE id=?",(rid,)).fetchone():raise ValueError("Unknown reviewer")
    fields={"decision","discipline","evidence_reference","assessment","limitations"}
    if not isinstance(data,dict) or set(data)!=fields or any(not isinstance(v,str) or not 1<=len(v.strip())<=2000 for v in data.values()):raise ValueError("Invalid assessment")
    if data["decision"] not in ("supported","inconclusive","revoked"):raise ValueError("Invalid decision")
    c.execute("INSERT INTO reviewer_credential_events VALUES(?,?,?,?)",(str(uuid.uuid4()),rid,json.dumps(data,sort_keys=True),time.time_ns()))
    return status(c,rid)
def status(c,rid):
    schema(c)
    r=c.execute("SELECT status FROM reviewers WHERE id=?",(rid,)).fetchone()
    if not r:raise ValueError("Unknown reviewer")
    e=c.execute("SELECT body FROM reviewer_credential_events WHERE reviewer=? ORDER BY created DESC,id DESC LIMIT 1",(rid,)).fetchone()
    d=json.loads(e[0]) if e else None
    return dict(reviewer=rid,account_status=r[0],assessment=d["decision"] if d else "not_assessed",discipline=d["discipline"] if d else None,operator_supported=bool(d and d["decision"]=="supported" and r[0]=="approved"),institutional_endorsement=False,independently_verified=False,publication_authority=False)
