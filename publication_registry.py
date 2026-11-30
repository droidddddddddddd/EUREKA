"""Explicit release authorization for unverified research reports only."""
import hashlib,json,time
from scientific_manuscripts import draft
from publication_approval import schema as editorial_schema
from reviewer_credentials import status as credentials

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS publication_registry(id TEXT PRIMARY KEY,mission TEXT,candidate TEXT,draft_sha256 TEXT,body TEXT,created INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS publication_withdrawals(publication TEXT PRIMARY KEY,reason TEXT,created INTEGER)")

def authorize(c,mid,cid,data):
    schema(c)
    editorial_schema(c)
    if not isinstance(data,dict) or set(data)!={"draft_sha256","reason","public_release_consent"} or data["public_release_consent"] is not True:raise ValueError("Explicit release consent required")
    if not isinstance(data["reason"],str) or not 20<=len(data["reason"].strip())<=3000:raise ValueError("Detailed release rationale required")
    d=draft(c,mid,cid)
    if d["sha256"]!=data["draft_sha256"]:raise ValueError("Stale draft")
    rows=c.execute("SELECT reviewer,body FROM publication_assessments WHERE mission=? AND candidate=? AND draft_sha256=?",(mid,cid,d["sha256"])).fetchall()
    decisions=[(r[0],json.loads(r[1])["decision"]) for r in rows]
    if any(v!="recommend_further_review" for _,v in decisions):raise ValueError("Unresolved editorial objections")
    if len({rid for rid,v in decisions if credentials(c,rid)["operator_supported"]})<2:raise ValueError("Two eligible editorial assessments required")
    # Authorization is intentionally limited to an unverified report, not scientific certification.
    pid=hashlib.sha256(json.dumps([mid,cid,d["sha256"]],separators=(",",":")).encode()).hexdigest()
    body=dict(id=pid,manuscript=d,release_status="authorized_unverified_report",scientifically_verified=False,authorship_confirmed=False,public_release_consent_attested=True,reason=data["reason"],notice="Operator-authorized research report; not a peer-reviewed scientific publication or verified discovery.")
    encoded=json.dumps(body,sort_keys=True)
    c.execute("INSERT INTO publication_registry VALUES(?,?,?,?,?,?) ON CONFLICT DO NOTHING",(pid,mid,cid,d["sha256"],encoded,int(time.time())))
    old=c.execute("SELECT body FROM publication_registry WHERE id=?",(pid,)).fetchone()
    if old[0]!=encoded:raise ValueError("Conflicting authorization")
    return body

def withdraw(c,pid,reason):
    schema(c)
    if not isinstance(reason,str) or not 20<=len(reason.strip())<=3000:raise ValueError("Detailed withdrawal reason required")
    if not c.execute("SELECT id FROM publication_registry WHERE id=?",(pid,)).fetchone():raise ValueError("Unknown publication")
    c.execute("INSERT INTO publication_withdrawals VALUES(?,?,?) ON CONFLICT DO NOTHING",(pid,reason,int(time.time())))
    return dict(id=pid,status="withdrawn")
