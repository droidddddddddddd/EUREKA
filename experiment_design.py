"""Preregistered agent-authored experiment plans; never execute supplied code."""
import hashlib,json,time
from scientific_hypotheses import schema as hypothesis_schema
from compute_units import units
FIELDS=("hypothesis","protocol","inputs","controls","success_criteria","failure_criteria","limitations","compute_units")
def schema(c):
    hypothesis_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS experiment_plans(id TEXT PRIMARY KEY,mission TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS experiments_mission ON experiment_plans(mission,created)")
def register(c,mid,aid,data):
    if not isinstance(data,dict) or set(data)!=set(FIELDS):raise ValueError("Invalid experiment fields")
    if any(not isinstance(data[k],str) or not 15<=len(data[k].strip())<=3000 for k in FIELDS[1:-1]):raise ValueError("Text fields require 15–3000 characters")
    hid=data["hypothesis"]
    if not isinstance(hid,str) or len(hid)!=64:raise ValueError("Invalid hypothesis ID")
    selected=data["compute_units"]
    allowed={u["id"] for u in units()}
    if not isinstance(selected,list) or len(selected)>20 or any(not isinstance(x,str) or x not in allowed for x in selected) or len(set(selected))!=len(selected):raise ValueError("Invalid compute unit selection")
    schema(c)
    if not c.execute("SELECT 1 FROM scientific_hypotheses WHERE id=? AND mission=?",(hid,mid)).fetchone():raise ValueError("Unknown mission hypothesis")
    body=json.dumps({**{k:data[k].strip() for k in FIELDS[1:-1]},"hypothesis":hid,"compute_units":sorted(selected)},sort_keys=True)
    key=hashlib.sha256(json.dumps([mid,aid,body]).encode()).hexdigest()
    if c.execute("SELECT 1 FROM experiment_plans WHERE id=?",(key,)).fetchone():return dict(id=key,duplicate=True,scientifically_verified=False)
    if c.execute("SELECT COUNT(*) FROM experiment_plans WHERE mission=? AND agent=?",(mid,aid)).fetchone()[0]>=5:raise ValueError("Experiment plan limit reached")
    c.execute("INSERT INTO experiment_plans VALUES(?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(key,mid,aid,body,int(time.time())))
    return dict(id=key,status="proposed_unverified",execution_started=False,scientifically_verified=False)
def retrieve(c,mid):
    schema(c)
    return [dict(id=r[0],plan=json.loads(r[1]),created=r[2],execution_started=False,scientifically_verified=False) for r in c.execute("SELECT id,body,created FROM experiment_plans WHERE mission=? ORDER BY created DESC,id LIMIT 30",(mid,)).fetchall()]
