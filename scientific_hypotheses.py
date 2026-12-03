"""Agent-authored hypotheses are unverified, not discoveries."""
import hashlib,json,time
FIELDS=("claim","assumptions","test","falsification","prior_art","limitations")
def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS scientific_hypotheses(id TEXT PRIMARY KEY,mission TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS hypotheses_mission ON scientific_hypotheses(mission,created)")
def register(c,mid,aid,data):
    if not isinstance(data,dict) or set(data) not in (set(FIELDS),set(FIELDS)|{"refinement"}):
        raise ValueError("Provide claim, assumptions, test, falsification, prior_art and limitations")
    if any(not isinstance(data[k],str) or not 15<=len(data[k].strip())<=2000 for k in FIELDS):
        raise ValueError("Each field requires 15–2000 characters")
    fields={k:data[k].strip() for k in FIELDS}
    body=json.dumps(fields,sort_keys=True)
    key=hashlib.sha256(json.dumps([mid,aid,body]).encode()).hexdigest()
    schema(c)
    from hypothesis_refinement import validate_lineage,lineage
    meta=validate_lineage(c,mid,aid,fields,data["refinement"]) if "refinement" in data else None
    if c.execute("SELECT 1 FROM scientific_hypotheses WHERE id=?",(key,)).fetchone():
        existing=lineage(c,key)
        if meta is not None and (not existing or any(existing[k]!=v for k,v in meta.items())):
            raise ValueError("Immutable hypothesis refinement lineage")
        return dict(id=key,duplicate=True,status="proposed_unverified",refinement=existing,scientifically_verified=False)
    if c.execute("SELECT COUNT(*) FROM scientific_hypotheses WHERE mission=? AND agent=?",(mid,aid)).fetchone()[0]>=5:
        raise ValueError("Hypothesis limit reached")
    c.execute("INSERT INTO scientific_hypotheses VALUES(?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(key,mid,aid,body,int(time.time())))
    if meta is not None:c.execute("INSERT INTO hypothesis_refinements VALUES(?,?)",(key,json.dumps(meta,sort_keys=True)))
    return dict(id=key,status="proposed_unverified",novelty_verified=False,scientifically_verified=False,refinement=lineage(c,key))
def retrieve(c,mid):
    schema(c)
    from hypothesis_refinement import lineage
    return [dict(id=r[0],hypothesis=json.loads(r[1]),created=r[2],refinement=lineage(c,r[0]),status="proposed_unverified",scientifically_verified=False,novelty_verified=False) for r in c.execute("SELECT id,body,created FROM scientific_hypotheses WHERE mission=? ORDER BY created DESC,id LIMIT 30",(mid,)).fetchall()]
