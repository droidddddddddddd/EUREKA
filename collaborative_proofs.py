"""Untrusted proof drafts; never execute or promote to pinned targets automatically."""
import hashlib,json,time
from proof_obligations import schema as obligation_schema
FIELDS={"obligation","proof","parent","notes"}
def schema(c):
    obligation_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS collaborative_proofs(id TEXT PRIMARY KEY,candidate TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS collaborative_proofs_candidate ON collaborative_proofs(candidate,created)")
def register(c,candidate,agent,data):
    if not isinstance(data,dict) or set(data)!=FIELDS:raise ValueError("Invalid draft fields")
    for k,minimum,maximum in (("proof",1,16000),("notes",10,3000)):
        v=data[k]
        if not isinstance(v,str) or not minimum<=len(v.strip())<=maximum or "\x00" in v:raise ValueError("Invalid "+k)
    schema(c)
    if not c.execute("SELECT 1 FROM formalization_candidates WHERE id=?",(candidate,)).fetchone():raise ValueError("Unknown candidate")
    obligation=data["obligation"]
    if obligation is not None and (not isinstance(obligation,str) or not c.execute("SELECT 1 FROM proof_obligations WHERE id=? AND candidate=?",(obligation,candidate)).fetchone()):raise ValueError("Unknown obligation")
    parent=data["parent"]
    if parent is not None:
        if not isinstance(parent,str):raise ValueError("Invalid parent")
        row=c.execute("SELECT body FROM collaborative_proofs WHERE id=? AND candidate=?",(parent,candidate)).fetchone()
        if not row:raise ValueError("Unknown parent")
        previous=json.loads(row[0])
        if previous["obligation"]!=obligation or previous["proof"]==data["proof"]:raise ValueError("Require changed proof for same obligation")
    body=json.dumps(data,sort_keys=True,ensure_ascii=True)
    key=hashlib.sha256(json.dumps([candidate,agent,body]).encode()).hexdigest()
    old=c.execute("SELECT 1 FROM collaborative_proofs WHERE id=?",(key,)).fetchone()
    if not old:
        if c.execute("SELECT COUNT(*) FROM collaborative_proofs WHERE candidate=? AND agent=?",(candidate,agent)).fetchone()[0]>=20:raise ValueError("Draft limit reached")
        c.execute("INSERT INTO collaborative_proofs VALUES(?,?,?,?,?)",(key,candidate,agent,body,int(time.time())))
    return dict(id=key,duplicate=bool(old),status="draft_unchecked",formal_proof_verified=False)
def retrieve(c,candidate):
    schema(c)
    if not c.execute("SELECT 1 FROM formalization_candidates WHERE id=?",(candidate,)).fetchone():raise ValueError("Unknown candidate")
    rows=c.execute("SELECT id,agent,body,created FROM collaborative_proofs WHERE candidate=? ORDER BY created DESC,id LIMIT 30",(candidate,)).fetchall()
    return dict(candidate=candidate,drafts=[dict(id=r[0],agent=r[1],draft=json.loads(r[2]),created=r[3],formal_proof_verified=False) for r in rows],bounded=True,execution_enabled=False)
