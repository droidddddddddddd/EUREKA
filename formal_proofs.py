"""Proof intake only. No execution or verification claims."""
import hashlib,time
from formal_catalog import schema as target_schema,mission_target

def schema(c):
    target_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS formal_proofs(id TEXT PRIMARY KEY,mission TEXT,agent TEXT,target_sha256 TEXT,proof TEXT,created INTEGER,UNIQUE(mission,agent,id))")

def enqueue(c,mid,agent,proof):
    if not isinstance(proof,str) or not 1<=len(proof.strip())<=16000 or "\x00" in proof:
        raise ValueError("Invalid proof artifact")
    schema(c)
    target=mission_target(c,mid)
    if not target:raise ValueError("No pinned formal target")
    h=target["target_sha256"]
    import json
    key=hashlib.sha256(json.dumps([mid,agent,h,proof],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    existing=c.execute("SELECT id FROM formal_proofs WHERE id=?",(key,)).fetchone()
    if not existing:
        if c.execute("SELECT count(*) FROM formal_proofs WHERE mission=? AND agent=?",(mid,agent)).fetchone()[0]>=5:
            raise ValueError("Proof artifact limit reached")
        c.execute("INSERT INTO formal_proofs VALUES(?,?,?,?,?,?)",(key,mid,agent,h,proof,int(time.time())))
    return {"artifact_id":key,"target_sha256":h,"status":"awaiting_checker","formal_proof_verified":False,"novelty_verified":False}
