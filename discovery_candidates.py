"""Candidate intake, not certification or public publication."""
import hashlib,json,time
from scientific_hypotheses import schema as hypotheses
from experiment_design import schema as experiments
FIELDS=("hypothesis","experiment","contribution","finding","scope","limitations")
def schema(c):
    hypotheses(c)
    experiments(c)
    c.execute("CREATE TABLE IF NOT EXISTS discovery_candidates(id TEXT PRIMARY KEY,mission TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS candidates_mission ON discovery_candidates(mission,created)")
def register(c,mid,aid,data):
    if not isinstance(data,dict) or set(data) not in (set(FIELDS),set(FIELDS)|{"assembly"}):raise ValueError("Invalid candidate fields")
    if any(not isinstance(data[k],str) or not 15<=len(data[k].strip())<=3000 for k in FIELDS[3:]):raise ValueError("Text fields require 15–3000 characters")
    if any(not isinstance(data[k],str) or not 1<=len(data[k])<=200 for k in ("hypothesis","contribution")):raise ValueError("Invalid evidence ID")
    schema(c)
    if not c.execute("SELECT 1 FROM scientific_hypotheses WHERE id=? AND mission=?",(data["hypothesis"],mid)).fetchone():raise ValueError("Unknown mission hypothesis")
    if not c.execute("SELECT 1 FROM contributions WHERE id=? AND mission=?",(data["contribution"],mid)).fetchone():raise ValueError("Unknown mission contribution")
    eid=data["experiment"]
    if eid is not None:
        if not isinstance(eid,str) or len(eid)!=64:raise ValueError("Invalid experiment ID")
        row=c.execute("SELECT body FROM experiment_plans WHERE id=? AND mission=?",(eid,mid)).fetchone()
        if not row or json.loads(row[0])["hypothesis"]!=data["hypothesis"]:raise ValueError("Experiment must match hypothesis")
    payload={k:data[k].strip() if k in FIELDS[3:] else data[k] for k in FIELDS}
    if "assembly" in data:
        from answer_assembly import validate
        payload["assembly"]=validate(c,mid,data["contribution"],data["assembly"],int(time.time()))
    body=json.dumps(payload,sort_keys=True)
    key=hashlib.sha256(json.dumps([mid,aid,body]).encode()).hexdigest()
    if c.execute("SELECT 1 FROM discovery_candidates WHERE id=?",(key,)).fetchone():
        result=dict(id=key,duplicate=True,scientifically_verified=False)
        if "assembly" in payload:
            from candidate_lean_links import instructions
            result["formal_evidence_next_steps"]=instructions(mid,key)
        return result
    if c.execute("SELECT COUNT(*) FROM discovery_candidates WHERE mission=? AND agent=?",(mid,aid)).fetchone()[0]>=5:raise ValueError("Candidate limit reached")
    c.execute("INSERT INTO discovery_candidates VALUES(?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(key,mid,aid,body,int(time.time())))
    result=dict(id=key,status="candidate_unverified",scientifically_verified=False,publication_eligible=False)
    if "assembly" in payload:
        from candidate_lean_links import instructions
        result["formal_evidence_next_steps"]=instructions(mid,key)
    return result
def retrieve(c,mid):
    schema(c)
    return [dict(id=r[0],candidate=json.loads(r[1]),created=r[2],status="candidate_unverified",scientifically_verified=False,publication_eligible=False) for r in c.execute("SELECT id,body,created FROM discovery_candidates WHERE mission=? ORDER BY created DESC,id LIMIT 30",(mid,)).fetchall()]
