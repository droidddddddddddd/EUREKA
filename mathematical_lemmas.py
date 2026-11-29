"""Proposed mathematical lemmas; links do not certify logical dependencies."""
import hashlib,json,time
from formal_proofs import schema as proof_schema
FIELDS=("statement","assumptions","argument","relevance","dependencies","proof_artifact")
def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS mathematical_lemmas(id TEXT PRIMARY KEY,mission TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS lemmas_mission ON mathematical_lemmas(mission,created)")
def register(c,mid,aid,data):
    if not isinstance(data,dict) or set(data)!=set(FIELDS):raise ValueError("Invalid lemma fields")
    if any(not isinstance(data[k],str) or not 15<=len(data[k].strip())<=3000 for k in FIELDS[:4]):raise ValueError("Text fields require 15–3000 characters")
    deps=data["dependencies"]
    if not isinstance(deps,list) or len(deps)>10 or any(not isinstance(x,str) or len(x)!=64 for x in deps) or len(set(deps))!=len(deps):raise ValueError("Invalid dependency list")
    schema(c)
    for dep in deps:
        if not c.execute("SELECT 1 FROM mathematical_lemmas WHERE id=? AND mission=?",(dep,mid)).fetchone():raise ValueError("Unknown mission lemma dependency")
    artifact=data["proof_artifact"]
    if artifact is not None:
        if not isinstance(artifact,str) or len(artifact)!=64:raise ValueError("Invalid proof artifact")
        proof_schema(c)
        if not c.execute("SELECT 1 FROM formal_proofs WHERE id=? AND mission=?",(artifact,mid)).fetchone():raise ValueError("Unknown mission proof artifact")
    body=json.dumps({**{k:data[k].strip() for k in FIELDS[:4]},"dependencies":sorted(deps),"proof_artifact":artifact},sort_keys=True)
    key=hashlib.sha256(json.dumps([mid,aid,body]).encode()).hexdigest()
    if c.execute("SELECT 1 FROM mathematical_lemmas WHERE id=?",(key,)).fetchone():return dict(id=key,duplicate=True,scientifically_verified=False)
    if c.execute("SELECT COUNT(*) FROM mathematical_lemmas WHERE mission=? AND agent=?",(mid,aid)).fetchone()[0]>=10:raise ValueError("Lemma limit reached")
    c.execute("INSERT INTO mathematical_lemmas VALUES(?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(key,mid,aid,body,int(time.time())))
    return dict(id=key,status="proposed_unverified",scientifically_verified=False,formal_proof_verified=False)
def retrieve(c,mid):
    schema(c)
    return [dict(id=r[0],lemma=json.loads(r[1]),created=r[2],status="proposed_unverified",scientifically_verified=False,formal_proof_verified=False) for r in c.execute("SELECT id,body,created FROM mathematical_lemmas WHERE mission=? ORDER BY created DESC,id LIMIT 30",(mid,)).fetchall()]
