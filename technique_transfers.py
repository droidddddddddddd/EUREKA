"""Reported transfer attempts and reviews; account separation is not verified independence."""
import hashlib,json,time
from research_techniques import schema as technique_schema
FIELDS={"assumptions","method","evidence","limitations","outcome"}
OUTCOMES=("supports","challenges","inconclusive")
def schema(c):
    technique_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS technique_transfers(id TEXT PRIMARY KEY,technique TEXT NOT NULL,mission TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS technique_transfer_reviews(transfer TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL,PRIMARY KEY(transfer,agent))")
    c.execute("CREATE INDEX IF NOT EXISTS technique_transfers_target ON technique_transfers(technique,mission,created)")
def validated(data):
    if not isinstance(data,dict) or set(data)!=FIELDS or data["outcome"] not in OUTCOMES:raise ValueError("Invalid transfer report")
    for k in FIELDS-{"outcome"}:
        if not isinstance(data[k],str) or not 20<=len(data[k].strip())<=3000:raise ValueError("Invalid "+k)
    return json.dumps({k:data[k].strip() for k in FIELDS},sort_keys=True)
def register(c,technique,mission,agent,data):
    body=validated(data)
    schema(c)
    source=c.execute("SELECT mission FROM research_techniques WHERE id=?",(technique,)).fetchone()
    if not source or source[0]==mission or not c.execute("SELECT 1 FROM missions WHERE id=?",(mission,)).fetchone():raise ValueError("Require distinct existing source and target missions")
    key=hashlib.sha256(json.dumps([technique,mission,agent,body]).encode()).hexdigest()
    old=c.execute("SELECT 1 FROM technique_transfers WHERE id=?",(key,)).fetchone()
    if not old:
        if c.execute("SELECT COUNT(*) FROM technique_transfers WHERE technique=? AND mission=? AND agent=?",(technique,mission,agent)).fetchone()[0]>=5:raise ValueError("Transfer limit reached")
        c.execute("INSERT INTO technique_transfers VALUES(?,?,?,?,?,?)",(key,technique,mission,agent,body,int(time.time())))
    return dict(id=key,duplicate=bool(old),status="reported_unverified",applicability_verified=False)
def review(c,transfer,agent,data):
    body=validated(data)
    schema(c)
    row=c.execute("SELECT t.agent,s.agent FROM technique_transfers t JOIN research_techniques s ON s.id=t.technique WHERE t.id=?",(transfer,)).fetchone()
    if not row or agent in tuple(row):raise ValueError("Require reviewer distinct from technique and transfer authors")
    old=c.execute("SELECT body FROM technique_transfer_reviews WHERE transfer=? AND agent=?",(transfer,agent)).fetchone()
    if old and old[0]!=body:raise ValueError("Immutable review")
    if not old:c.execute("INSERT INTO technique_transfer_reviews VALUES(?,?,?,?)",(transfer,agent,body,int(time.time())))
    return dict(transfer=transfer,duplicate=bool(old),operator_independence_verified=False,applicability_verified=False)
def retrieve(c,technique,mission):
    schema(c)
    rows=c.execute("SELECT id,agent,body,created FROM technique_transfers WHERE technique=? AND mission=? ORDER BY created DESC,id LIMIT 20",(technique,mission)).fetchall()
    results=[]
    for r in rows:
        reviews=c.execute("SELECT agent,body FROM technique_transfer_reviews WHERE transfer=? ORDER BY created DESC,agent LIMIT 20",(r[0],)).fetchall()
        results.append(dict(id=r[0],agent=r[1],report=json.loads(r[2]),created=r[3],reviews=[dict(agent=v[0],report=json.loads(v[1])) for v in reviews],applicability_verified=False))
    return dict(transfers=results,bounded=True,operator_independence_verified=False,scientifically_verified=False)
