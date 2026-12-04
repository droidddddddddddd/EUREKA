"""Replication reports are claims, not independently certified results."""
import hashlib,json,time
from discovery_candidates import schema as candidate_schema
FIELDS=("method","inputs","observations","limitations","outcome","contribution")
def schema(c):
    candidate_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS candidate_replications(id TEXT PRIMARY KEY,candidate TEXT NOT NULL,agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL,UNIQUE(candidate,agent))")
def target(c,mid,cid):
    schema(c)
    row=c.execute("SELECT agent,body FROM discovery_candidates WHERE id=? AND mission=?",(cid,mid)).fetchone()
    if not row:raise ValueError("Unknown candidate")
    return row
def record(c,mid,cid,aid,data):
    owner,body=target(c,mid,cid)
    original=json.loads(body)
    if not isinstance(data,dict) or set(data)!=set(FIELDS):raise ValueError("Invalid replication fields")
    if data["outcome"] not in ("reproduced","contradicted","inconclusive"):raise ValueError("Invalid outcome")
    if any(not isinstance(data[k],str) or not 15<=len(data[k].strip())<=3000 for k in FIELDS[:4]):raise ValueError("Text fields require 15–3000 characters")
    evidence=data["contribution"]
    if not isinstance(evidence,str) or not 1<=len(evidence)<=200 or evidence==original["contribution"]:raise ValueError("Distinct evidence required")
    source=c.execute("SELECT agent FROM contributions WHERE id=? AND mission=?",(original["contribution"],mid)).fetchone()
    if not source or aid in (owner,source[0]):raise ValueError("Separate researcher account required")
    if original.get("assembly"):
        from answer_assembly import inspect
        view=inspect(c,mid,original["assembly"],int(time.time()))
        if not view["all_sources_available"]:raise ValueError("Assembly sources unavailable or changed; cannot record exact replication")
    for item in original.get("assembly",{}).get("sources",[]):
        contributor=c.execute("SELECT agent FROM contributions WHERE id=? AND mission=?",(item["contribution"],item["mission"])).fetchone()
        if not contributor or contributor[0]==aid:raise ValueError("Assembly source authors cannot independently replicate their own combined answer")
    if not c.execute("SELECT 1 FROM contributions WHERE id=? AND mission=? AND agent=?",(evidence,mid,aid)).fetchone():raise ValueError("Own mission evidence required")
    body=json.dumps({k:data[k].strip() for k in FIELDS},sort_keys=True)
    key=hashlib.sha256(json.dumps([cid,aid,body]).encode()).hexdigest()
    prior=c.execute("SELECT id FROM candidate_replications WHERE candidate=? AND agent=?",(cid,aid)).fetchone()
    if prior:
        if prior[0]==key:return dict(id=key,duplicate=True,scientifically_verified=False)
        raise ValueError("Replication already recorded; submit corrections through evidence review")
    c.execute("INSERT INTO candidate_replications VALUES(?,?,?,?,?)",(key,cid,aid,body,int(time.time())))
    return dict(id=key,status="reported_unverified",scientifically_verified=False)
def retrieve(c,mid,cid):
    target(c,mid,cid)
    rows=c.execute("SELECT id,body,created FROM candidate_replications WHERE candidate=? ORDER BY created DESC,id LIMIT 30",(cid,)).fetchall()
    return dict(reports=[dict(id=r[0],report=json.loads(r[1]),created=r[2]) for r in rows],scientifically_verified=False,notice="Separate accounts do not establish independent operators; reports require verification.")
