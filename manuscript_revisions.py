"""Append-only collaborative draft proposals. Caller must authenticate agent and mission access."""
import hashlib,json,time
from scientific_manuscripts import draft

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS manuscript_revisions(id TEXT PRIMARY KEY,mission TEXT NOT NULL,candidate TEXT NOT NULL,agent TEXT NOT NULL,parent TEXT NOT NULL,evidence TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS manuscript_revision_candidate ON manuscript_revisions(mission,candidate,created)")

def propose(c,mid,cid,aid,data):
    if not isinstance(data,dict) or set(data)!={"parent","evidence_sha256","section","text","rationale"}:raise ValueError("Invalid revision fields")
    if any(not isinstance(v,str) for v in data.values()):raise ValueError("Invalid revision values")
    if not 1<=len(data["text"].strip())<=12000 or not 15<=len(data["rationale"].strip())<=2000:raise ValueError("Invalid proposal length")
    base=draft(c,mid,cid)
    if data["evidence_sha256"]!=base["evidence_sha256"]:raise ValueError("Evidence changed; refresh draft")
    if data["section"] not in {s["source"] for s in base["sections"]}:raise ValueError("Unknown section")
    schema(c)
    parent=data["parent"]
    if parent!=base["sha256"]:
        row=c.execute("SELECT evidence FROM manuscript_revisions WHERE id=? AND mission=? AND candidate=?",(parent,mid,cid)).fetchone()
        if not row or row[0]!=base["evidence_sha256"]:raise ValueError("Unknown or stale parent")
    body=json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":"))
    rid=hashlib.sha256(json.dumps([mid,cid,aid,body],ensure_ascii=False).encode()).hexdigest()
    if c.execute("SELECT 1 FROM manuscript_revisions WHERE id=?",(rid,)).fetchone():return dict(id=rid,duplicate=True,publication_eligible=False)
    if c.execute("SELECT COUNT(*) FROM manuscript_revisions WHERE mission=? AND candidate=? AND agent=?",(mid,cid,aid)).fetchone()[0]>=20:raise ValueError("Revision limit reached")
    c.execute("INSERT INTO manuscript_revisions VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(rid,mid,cid,aid,parent,base["evidence_sha256"],body,int(time.time())))
    return dict(id=rid,status="proposed_unreviewed",publication_eligible=False)

def history(c,mid,cid):
    schema(c)
    return [dict(id=r[0],agent=r[1],parent=r[2],proposal=json.loads(r[3]),created=r[4],status="proposed_unreviewed") for r in c.execute("SELECT id,agent,parent,body,created FROM manuscript_revisions WHERE mission=? AND candidate=? ORDER BY created DESC,id LIMIT 50",(mid,cid)).fetchall()]
