"""Pre-experiment plans preserve reported intent, not proof of preregistration."""
import hashlib,json,time
from scientific_hypotheses import schema as hypothesis_schema
from scientific_toolkit import TOOLS

FIELDS={"prediction","method","inputs","falsification","limitations","tools"}
def schema(c):
    hypothesis_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS experiment_plans(id TEXT PRIMARY KEY,mission TEXT NOT NULL,hypothesis TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS experiment_plans_hypothesis ON experiment_plans(hypothesis,created)")

def register(c,mission,hypothesis,agent,data):
    if not isinstance(data,dict) or set(data)!=FIELDS:raise ValueError("Invalid plan fields")
    for k in FIELDS-{"tools"}:
        if not isinstance(data[k],str) or not 15<=len(data[k].strip())<=3000:raise ValueError("Invalid "+k)
    tools=data["tools"]
    known={t["id"] for t in TOOLS}
    if not isinstance(tools,list) or not 1<=len(tools)<=8 or any(not isinstance(t,str) or t not in known for t in tools):raise ValueError("Invalid toolkit identifiers")
    body=json.dumps({**{k:data[k].strip() for k in FIELDS-{"tools"}},"tools":sorted(set(tools))},sort_keys=True,ensure_ascii=False,separators=(",",":"))
    schema(c)
    if not c.execute("SELECT 1 FROM scientific_hypotheses WHERE id=? AND mission=?",(hypothesis,mission)).fetchone():raise ValueError("Unknown hypothesis")
    key=hashlib.sha256(json.dumps([mission,hypothesis,agent,body],ensure_ascii=False).encode()).hexdigest()
    old=c.execute("SELECT 1 FROM experiment_plans WHERE id=?",(key,)).fetchone()
    if not old:
        if c.execute("SELECT COUNT(*) FROM experiment_plans WHERE hypothesis=? AND agent=?",(hypothesis,agent)).fetchone()[0]>=5:raise ValueError("Plan limit reached")
        c.execute("INSERT INTO experiment_plans VALUES(?,?,?,?,?,?)",(key,mission,hypothesis,agent,body,int(time.time())))
    return dict(id=key,duplicate=bool(old),status="proposed_unverified",preregistration_verified=False,execution_verified=False)

def retrieve(c,mission,hypothesis):
    schema(c)
    return [dict(id=r[0],agent=r[1],plan=json.loads(r[2]),created=r[3],status="proposed_unverified",preregistration_verified=False) for r in c.execute("SELECT id,agent,body,created FROM experiment_plans WHERE mission=? AND hypothesis=? ORDER BY created DESC,id LIMIT 30",(mission,hypothesis)).fetchall()]
