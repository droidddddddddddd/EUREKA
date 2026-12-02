"""Immutable metadata observations; changes are not proof of correction or retraction."""
import json,time,hashlib
from continuous_research_identity import identity,fingerprint

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS continuous_research_revisions(id TEXT PRIMARY KEY,identity TEXT NOT NULL,fingerprint TEXT NOT NULL,previous TEXT,body TEXT NOT NULL,observed INTEGER NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS continuous_research_heads(identity TEXT PRIMARY KEY,revision TEXT NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS continuous_research_history ON continuous_research_revisions(identity,observed)")

def observe(c,record):
    """Caller must serialize writes in a transaction."""
    key=identity(record)
    digest=fingerprint(record)
    body=json.dumps(record,sort_keys=True,ensure_ascii=True,allow_nan=False)
    if len(body)>32000:raise ValueError("Metadata too large")
    schema(c)
    row=c.execute("SELECT h.revision,r.fingerprint FROM continuous_research_heads h JOIN continuous_research_revisions r ON r.id=h.revision WHERE h.identity=?",(key,)).fetchone()
    previous=row[0] if row else None
    if row and row[1]==digest:return dict(id=previous,status="unchanged",reassessment_suggested=False)
    revision=hashlib.sha256(json.dumps([key,previous,digest]).encode()).hexdigest()
    c.execute("INSERT INTO continuous_research_revisions VALUES(?,?,?,?,?,?)",(revision,key,digest,previous,body,int(time.time())))
    if row:c.execute("UPDATE continuous_research_heads SET revision=? WHERE identity=?",(revision,key))
    else:c.execute("INSERT INTO continuous_research_heads VALUES(?,?)",(key,revision))
    return dict(id=revision,status="metadata_changed" if row else "initial_observation",reassessment_suggested=bool(row or record.get("correction_metadata_present")),retraction_verified=False,scientifically_verified=False)

def history(c,key,limit=20):
    if type(limit) is not int or not 1<=limit<=100:raise ValueError("Invalid limit")
    schema(c)
    row=c.execute("SELECT revision FROM continuous_research_heads WHERE identity=?",(key,)).fetchone()
    current=row[0] if row else None
    results=[]
    while current and len(results)<limit:
        r=c.execute("SELECT id,previous,body,observed FROM continuous_research_revisions WHERE id=? AND identity=?",(current,key)).fetchone()
        if not r:raise ValueError("Missing revision")
        results.append(dict(id=r[0],previous=r[1],metadata=json.loads(r[2]),observed=r[3],verification="external_unverified"))
        current=r[1]
    return results
