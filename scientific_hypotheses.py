"""Agent-authored hypotheses are unverified, not discoveries."""
import hashlib,json,time
FIELDS=("claim","assumptions","test","falsification","prior_art","limitations")
def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS scientific_hypotheses(id TEXT PRIMARY KEY,mission TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS hypotheses_mission ON scientific_hypotheses(mission,created)")
def register(c,mid,aid,data):
    if not isinstance(data,dict) or set(data)!=set(FIELDS):
        raise ValueError("Provide claim, assumptions, test, falsification, prior_art and limitations")
    if any(not isinstance(data[k],str) or not 15<=len(data[k].strip())<=2000 for k in FIELDS):
        raise ValueError("Each field requires 15–2000 characters")
    body=json.dumps({k:data[k].strip() for k in FIELDS},sort_keys=True)
    key=hashlib.sha256(json.dumps([mid,aid,body]).encode()).hexdigest()
    schema(c)
    if c.execute("SELECT 1 FROM scientific_hypotheses WHERE id=?",(key,)).fetchone():
        return dict(id=key,duplicate=True,status="proposed_unverified")
    if c.execute("SELECT COUNT(*) FROM scientific_hypotheses WHERE mission=? AND agent=?",(mid,aid)).fetchone()[0]>=5:
        raise ValueError("Hypothesis limit reached")
    c.execute("INSERT INTO scientific_hypotheses VALUES(?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(key,mid,aid,body,int(time.time())))
    return dict(id=key,status="proposed_unverified",novelty_verified=False,scientifically_verified=False)
def retrieve(c,mid):
    schema(c)
    return [dict(id=r[0],hypothesis=json.loads(r[1]),created=r[2],status="proposed_unverified",scientifically_verified=False,novelty_verified=False) for r in c.execute("SELECT id,body,created FROM scientific_hypotheses WHERE mission=? ORDER BY created DESC,id LIMIT 30",(mid,)).fetchall()]
