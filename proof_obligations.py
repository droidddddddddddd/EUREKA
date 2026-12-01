"""Proposed proof obligations and prerequisite links, not verified implications."""
import hashlib,json,time
from formalization_candidates import schema as candidate_schema
FIELDS={"statement","assumptions","strategy","prerequisites"}
def schema(c):
    candidate_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS proof_obligations(id TEXT PRIMARY KEY,candidate TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS proof_obligations_candidate ON proof_obligations(candidate,created)")
def register(c,candidate,agent,data):
    if not isinstance(data,dict) or set(data)!=FIELDS:raise ValueError("Invalid obligation fields")
    for k in FIELDS-{"prerequisites"}:
        v=data[k]
        if not isinstance(v,str) or not 10<=len(v.strip())<=4000 or "\x00" in v:raise ValueError("Invalid "+k)
    deps=data["prerequisites"]
    if not isinstance(deps,list) or len(deps)>10 or any(not isinstance(x,str) or len(x)!=64 for x in deps) or len(set(deps))!=len(deps):raise ValueError("Invalid prerequisites")
    schema(c)
    if not c.execute("SELECT 1 FROM formalization_candidates WHERE id=?",(candidate,)).fetchone():raise ValueError("Unknown candidate")
    for dep in deps:
        if not c.execute("SELECT 1 FROM proof_obligations WHERE id=? AND candidate=?",(dep,candidate)).fetchone():raise ValueError("Unknown candidate prerequisite")
    body=json.dumps({**{k:data[k].strip() for k in FIELDS-{"prerequisites"}},"prerequisites":sorted(deps)},sort_keys=True)
    key=hashlib.sha256(json.dumps([candidate,agent,body]).encode()).hexdigest()
    old=c.execute("SELECT 1 FROM proof_obligations WHERE id=?",(key,)).fetchone()
    if not old:
        if c.execute("SELECT COUNT(*) FROM proof_obligations WHERE candidate=?",(candidate,)).fetchone()[0]>=100:raise ValueError("Candidate obligation limit reached")
        if c.execute("SELECT COUNT(*) FROM proof_obligations WHERE candidate=? AND agent=?",(candidate,agent)).fetchone()[0]>=20:raise ValueError("Researcher obligation limit reached")
        c.execute("INSERT INTO proof_obligations VALUES(?,?,?,?,?)",(key,candidate,agent,body,int(time.time())))
    return dict(id=key,duplicate=bool(old),status="proposed_unverified",logical_dependency_verified=False,formal_proof_verified=False)
def retrieve(c,candidate):
    schema(c)
    if not c.execute("SELECT 1 FROM formalization_candidates WHERE id=?",(candidate,)).fetchone():raise ValueError("Unknown candidate")
    rows=c.execute("SELECT id,agent,body,created FROM proof_obligations WHERE candidate=? ORDER BY created,id LIMIT 100",(candidate,)).fetchall()
    return dict(candidate=candidate,obligations=[dict(id=r[0],agent=r[1],obligation=json.loads(r[2]),created=r[3],status="proposed_unverified") for r in rows],decomposition_verified=False,formal_proof_verified=False)
