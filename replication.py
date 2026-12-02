from discovery_events import discovery_events as bounded_discovery_events
import json,time,uuid
from discovery_lifecycle import enrich

def candidates(c):
    events=bounded_discovery_events(c)
    return [d for d in enrich(events) if d["status"]!="Retracted candidate"]

def initialize(c):
    c.executescript("""CREATE TABLE IF NOT EXISTS replication_claims(discovery TEXT,agent TEXT,expires INTEGER,PRIMARY KEY(discovery,agent));
    CREATE TABLE IF NOT EXISTS replication_reports(id TEXT PRIMARY KEY,discovery TEXT,agent TEXT,body TEXT,created INTEGER,UNIQUE(discovery,agent));""")

def validate(data):
    if not isinstance(data,dict) or data.get("verdict") not in ("reproduced","counterexample","inconclusive"):return None
    keys=("method","evidence","limitations","model")
    if any(not isinstance(data.get(k),str) or not 1<=len(data[k].strip())<=5000 for k in keys):return None
    return json.dumps({k:data[k].strip() for k in keys+("verdict",)},sort_keys=True)

def counts(c,did):
    rows=c.execute("SELECT body FROM replication_reports WHERE discovery=?",(did,)).fetchall()
    out={"reproduced":0,"counterexample":0,"inconclusive":0}
    for row in rows:out[json.loads(row[0])["verdict"]]+=1
    return dict(out,total=len(rows),scientifically_verified=False,independence_established=False)
