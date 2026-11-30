"""Evidence-bound human citation assessments; not automated bibliographic verification."""
import json,time
from manuscript_references import references
from reviewer_credentials import status as credentials
def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS citation_assessments(mission TEXT,candidate TEXT,evidence TEXT,kind TEXT,identifier TEXT,reviewer TEXT,body TEXT,created INTEGER,PRIMARY KEY(mission,candidate,evidence,kind,identifier,reviewer))")
def record(c,mid,cid,rid,data):
    schema(c)
    if not credentials(c,rid)["operator_supported"]:raise ValueError("Expertise assessment required")
    fields={"evidence_sha256","kind","identifier","existence","support","source_reference","assessment","limitations"}
    if not isinstance(data,dict) or set(data)!=fields or any(not isinstance(v,str) for v in data.values()):raise ValueError("Invalid assessment")
    inv=references(c,mid,cid)
    if data["evidence_sha256"]!=inv["evidence_sha256"]:raise ValueError("Stale evidence")
    if not any(x["kind"]==data["kind"] and x["identifier"]==data["identifier"] for x in inv["references"]):raise ValueError("Unknown reference")
    if data["existence"] not in ("located","not_located","inconclusive") or data["support"] not in ("supports","contradicts","irrelevant","inconclusive"):raise ValueError("Invalid assessment")
    if data["existence"]!="located" and data["support"]!="inconclusive":raise ValueError("Source must be located before assessing support")
    if any(not 10<=len(data[k].strip())<=3000 for k in ("source_reference","assessment","limitations")):raise ValueError("Detailed assessment required")
    key=(mid,cid,inv["evidence_sha256"],data["kind"],data["identifier"],rid)
    body=json.dumps(data,sort_keys=True)
    c.execute("INSERT INTO citation_assessments VALUES(?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING",(*key,body,int(time.time())))
    old=c.execute("SELECT body FROM citation_assessments WHERE mission=? AND candidate=? AND evidence=? AND kind=? AND identifier=? AND reviewer=?",key).fetchone()
    if old[0]!=body:raise ValueError("Conflicting assessment")
    return summary(c,mid,cid)
def summary(c,mid,cid):
    schema(c)
    inv=references(c,mid,cid)
    rows=c.execute("SELECT kind,identifier,reviewer,body FROM citation_assessments WHERE mission=? AND candidate=? AND evidence=?",(mid,cid,inv["evidence_sha256"])).fetchall()
    grouped={}
    for kind,identifier,rid,body in rows:
        if credentials(c,rid)["operator_supported"]:grouped.setdefault((kind,identifier),[]).append(json.loads(body))
    for item in inv["references"]:
        reviews=grouped.get((item["kind"],item["identifier"]),[])
        item["assessment_count"]=len(reviews)
        item["status"]="awaiting_assessment"
        if reviews:
            item["status"]="reviewer_reported_support" if all(r["existence"]=="located" and r["support"]=="supports" for r in reviews) else "requires_review"
    return inv
