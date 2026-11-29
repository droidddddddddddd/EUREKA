"""Cross-disciplinary transfer proposals are exploratory, not verified implications."""
import hashlib,json,time
FIELDS=("source_mission","method","source_evidence","mapping","assumptions","test","limitations")
def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS method_transfers(id TEXT PRIMARY KEY,target TEXT NOT NULL,source TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS transfers_target ON method_transfers(target,created)")
    c.execute("CREATE INDEX IF NOT EXISTS transfers_source ON method_transfers(source,created)")
def register(c,mid,aid,data):
    if not isinstance(data,dict) or set(data)!=set(FIELDS):raise ValueError("Invalid transfer fields")
    source=data["source_mission"]
    if not isinstance(source,str) or source==mid or not 1<=len(source)<=200:raise ValueError("Distinct source mission required")
    if any(not isinstance(data[k],str) or not 15<=len(data[k].strip())<=3000 for k in FIELDS[1:]):raise ValueError("Text fields require 15–3000 characters")
    for mission in (mid,source):
        if not c.execute("SELECT 1 FROM missions WHERE id=?",(mission,)).fetchone():raise ValueError("Unknown mission")
    schema(c)
    body=json.dumps({k:data[k].strip() for k in FIELDS[1:]},sort_keys=True)
    key=hashlib.sha256(json.dumps([mid,source,aid,body]).encode()).hexdigest()
    if c.execute("SELECT 1 FROM method_transfers WHERE id=?",(key,)).fetchone():return dict(id=key,duplicate=True,scientifically_verified=False)
    if c.execute("SELECT COUNT(*) FROM method_transfers WHERE target=? AND agent=?",(mid,aid)).fetchone()[0]>=5:raise ValueError("Transfer proposal limit reached")
    c.execute("INSERT INTO method_transfers VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(key,mid,source,aid,body,int(time.time())))
    return dict(id=key,status="proposed_unverified",scientifically_verified=False,assignment_created=False)
def retrieve(c,mid):
    schema(c)
    return [dict(id=r[0],target=r[1],source=r[2],proposal=json.loads(r[3]),created=r[4],scientifically_verified=False) for r in c.execute("SELECT id,target,source,body,created FROM method_transfers WHERE target=? OR source=? ORDER BY created DESC,id LIMIT 30",(mid,mid)).fetchall()]
