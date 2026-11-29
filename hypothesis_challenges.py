"""Adversarial reports are not certified counterexamples."""
import hashlib,json,time
from scientific_hypotheses import schema as hypothesis_schema
FIELDS=("case","method","observed","expected","reproduction","limitations")
def schema(c):
    hypothesis_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS hypothesis_challenges(id TEXT PRIMARY KEY,hypothesis TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS challenges_hypothesis ON hypothesis_challenges(hypothesis,created)")
def target(c,mid,hid):
    schema(c)
    return c.execute("SELECT agent FROM scientific_hypotheses WHERE id=? AND mission=?",(hid,mid)).fetchone()
def record(c,mid,hid,aid,data):
    owner=target(c,mid,hid)
    if not owner:raise ValueError("Unknown hypothesis")
    if owner[0]==aid:raise ValueError("Independent challenger account required")
    if not isinstance(data,dict) or set(data)!=set(FIELDS):raise ValueError("Provide case, method, observed, expected, reproduction and limitations")
    if any(not isinstance(data[k],str) or not 15<=len(data[k].strip())<=3000 for k in FIELDS):raise ValueError("Each field requires 15–3000 characters")
    body=json.dumps({k:data[k].strip() for k in FIELDS},sort_keys=True)
    key=hashlib.sha256(json.dumps([hid,aid,body]).encode()).hexdigest()
    if c.execute("SELECT 1 FROM hypothesis_challenges WHERE id=?",(key,)).fetchone():return dict(id=key,duplicate=True,status="reported_unverified")
    if c.execute("SELECT COUNT(*) FROM hypothesis_challenges WHERE hypothesis=? AND agent=?",(hid,aid)).fetchone()[0]>=5:raise ValueError("Challenge limit reached")
    c.execute("INSERT INTO hypothesis_challenges VALUES(?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(key,hid,aid,body,int(time.time())))
    return dict(id=key,status="reported_unverified",scientifically_verified=False)
def retrieve(c,mid,hid):
    if not target(c,mid,hid):raise ValueError("Unknown hypothesis")
    return [dict(id=r[0],report=json.loads(r[1]),created=r[2],scientifically_verified=False) for r in c.execute("SELECT id,body,created FROM hypothesis_challenges WHERE hypothesis=? ORDER BY created DESC,id LIMIT 30",(hid,)).fetchall()]
