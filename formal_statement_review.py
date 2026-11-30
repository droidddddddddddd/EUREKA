"""Statement fidelity assessments, separate from proof checking and certification."""
import hashlib,json,time
from formal_catalog import schema as target_schema,mission_target

def schema(c):
    target_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS formal_statement_reviews(mission TEXT,reviewer TEXT,manifest_sha256 TEXT,body TEXT,created INTEGER,PRIMARY KEY(mission,reviewer,manifest_sha256))")

def snapshot(c,mid):
    schema(c)
    t=mission_target(c,mid)
    if not t:raise ValueError("Unknown formal target")
    source=t["source"]
    if hashlib.sha256(source["target"].encode()).hexdigest()!=t["target_sha256"]:raise ValueError("Target integrity mismatch")
    digest=hashlib.sha256(json.dumps(source,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return dict(mission=mid,source=source,target_sha256=t["target_sha256"],manifest_sha256=digest)

def record(c,mid,reviewer,data):
    t=snapshot(c,mid)
    fields={"manifest_sha256","decision","original_source","assumptions","equivalence","limitations","conflicts"}
    if not isinstance(data,dict) or set(data)!=fields or any(not isinstance(v,str) for v in data.values()):raise ValueError("Invalid statement review")
    if data["manifest_sha256"]!=t["manifest_sha256"]:raise ValueError("Stale target manifest")
    if data["decision"] not in ("faithful","not_faithful","inconclusive"):raise ValueError("Invalid decision")
    if any(not 10<=len(data[k].strip())<=4000 for k in fields-{"manifest_sha256","decision"}):raise ValueError("Detailed assessment required")
    body=json.dumps(data,sort_keys=True)
    old=c.execute("SELECT body FROM formal_statement_reviews WHERE mission=? AND reviewer=? AND manifest_sha256=?",(mid,reviewer,t["manifest_sha256"])).fetchone()
    if old and old[0]!=body:raise ValueError("Conflicting immutable review")
    if not old:c.execute("INSERT INTO formal_statement_reviews VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING",(mid,reviewer,t["manifest_sha256"],body,int(time.time())))
    return status(c,mid)

def status(c,mid):
    t=snapshot(c,mid)
    rows=c.execute("SELECT body FROM formal_statement_reviews WHERE mission=? AND manifest_sha256=?",(mid,t["manifest_sha256"])).fetchall()
    decisions=[json.loads(r[0])["decision"] for r in rows]
    state="awaiting_review"
    if "not_faithful" in decisions:state="objection_recorded"
    elif "inconclusive" in decisions:state="inconclusive"
    elif decisions:state="fidelity_supported_unverified"
    return dict(mission=mid,manifest_sha256=t["manifest_sha256"],review_count=len(decisions),status=state,expert_credentials_verified=False,statement_certified=False,formal_proof_verified=False,novelty_verified=False)
