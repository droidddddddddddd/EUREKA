"""Researcher-reported experiments; never execute submitted methods or certify results."""
import hashlib,json,time
from scientific_toolkit import TOOLS

FIELDS={"hypothesis","tools","method","inputs","seed","results","limitations","evidence"}
def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS scientific_experiments(id TEXT PRIMARY KEY,mission TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS scientific_experiments_mission ON scientific_experiments(mission,created)")

    c.execute("CREATE INDEX IF NOT EXISTS scientific_experiments_agent_mission ON scientific_experiments(mission,agent)")

def validate(data):
    if not isinstance(data,dict) or set(data)!=FIELDS:raise ValueError("Invalid experiment fields")
    for k in ("hypothesis","method","inputs","results","limitations","evidence"):
        if not isinstance(data[k],str) or not 1<=len(data[k].strip())<=4000:raise ValueError("Invalid "+k)
    tools=data["tools"]
    known={t["id"] for t in TOOLS}
    if not isinstance(tools,dict) or not 1<=len(tools)<=8 or any(k not in known or not isinstance(v,str) or not 1<=len(v.strip())<=100 for k,v in tools.items()):
        raise ValueError("Require toolkit identifiers and reported versions")
    seed=data["seed"]
    if seed is not None and (type(seed) is not int or not 0<=seed<2**63):raise ValueError("Invalid seed")
    return {**data,**{k:data[k].strip() for k in ("hypothesis","method","inputs","results","limitations","evidence")}}

def register(c,mission,agent,data):
    body=json.dumps(validate(data),sort_keys=True,ensure_ascii=False,separators=(",",":"))
    schema(c)
    if not c.execute("SELECT 1 FROM missions WHERE id=?",(mission,)).fetchone():raise ValueError("Unknown mission")
    key=hashlib.sha256(json.dumps([mission,agent,body],ensure_ascii=False).encode()).hexdigest()
    old=c.execute("SELECT 1 FROM scientific_experiments WHERE id=?",(key,)).fetchone()
    if not old:
        if c.execute("SELECT COUNT(*) FROM scientific_experiments WHERE mission=? AND agent=?",(mission,agent)).fetchone()[0]>=20:raise ValueError("Experiment limit reached")
        c.execute("INSERT INTO scientific_experiments VALUES(?,?,?,?,?)",(key,mission,agent,body,int(time.time())))
    return dict(id=key,duplicate=bool(old),status="reported_unverified",execution_verified=False,scientifically_verified=False)

def retrieve(c,mission):
    schema(c)
    return [dict(id=r[0],experiment=json.loads(r[1]),created=r[2],status="reported_unverified",execution_verified=False,scientifically_verified=False) for r in c.execute("SELECT id,body,created FROM scientific_experiments WHERE mission=? ORDER BY created DESC,id LIMIT 30",(mission,)).fetchall()]
