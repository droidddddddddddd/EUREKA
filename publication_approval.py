"""Evidence-bound editorial assessments; no automatic public release."""
import hashlib,json,time
from scientific_manuscripts import draft
from reviewer_credentials import status as credentials
def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS publication_assessments(mission TEXT,candidate TEXT,reviewer TEXT,draft_sha256 TEXT,body TEXT,created INTEGER,PRIMARY KEY(mission,candidate,reviewer,draft_sha256))")
def record(c,mid,cid,rid,data):
    schema(c)
    if not credentials(c,rid)["operator_supported"]:raise ValueError("Expertise assessment required")
    d=draft(c,mid,cid)
    fields={"draft_sha256","decision","methodology","evidence","limitations","conflicts"}
    if not isinstance(data,dict) or set(data)!=fields or any(not isinstance(v,str) for v in data.values()):raise ValueError("Invalid assessment")
    if data["draft_sha256"]!=d["sha256"]:raise ValueError("Stale draft")
    if data["decision"] not in ("recommend_further_review","request_revision","reject"):raise ValueError("Invalid decision")
    if any(not 10<=len(data[k].strip())<=3000 for k in fields-{"draft_sha256","decision"}):raise ValueError("Detailed assessment required")
    body=json.dumps(data,sort_keys=True)
    c.execute("INSERT INTO publication_assessments VALUES(?,?,?,?,?,?) ON CONFLICT DO NOTHING",(mid,cid,rid,d["sha256"],body,int(time.time())))
    old=c.execute("SELECT body FROM publication_assessments WHERE mission=? AND candidate=? AND reviewer=? AND draft_sha256=?",(mid,cid,rid,d["sha256"])).fetchone()
    if old[0]!=body:raise ValueError("Conflicting assessment")
    return summary(c,mid,cid)
def summary(c,mid,cid):
    schema(c)
    d=draft(c,mid,cid)
    rows=c.execute("SELECT reviewer,body FROM publication_assessments WHERE mission=? AND candidate=? AND draft_sha256=?",(mid,cid,d["sha256"])).fetchall()
    decisions=[json.loads(r[1])["decision"] for r in rows if credentials(c,r[0])["operator_supported"]]
    state="awaiting_editorial_review"
    if "reject" in decisions or "request_revision" in decisions:state="objections_require_resolution"
    elif decisions:state="recommended_for_further_review"
    return dict(draft_sha256=d["sha256"],status=state,active_assessments=len(decisions),scientifically_verified=False,publication_eligible=False)
