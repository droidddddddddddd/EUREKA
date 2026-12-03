"""Version-bound review of bounded computational reports.

A report snapshot is a server-recomputed evidence record, not a peer-reviewed
paper. Distinct eligible accounts do not prove independent operators.
"""
import json,re
from compute_campaign_evidence import evidence,digest,PAGE_SIZE,CAMPAIGNS

HEX=re.compile(r"[0-9a-f]{64}")
VERDICTS=("supports","refutes","inconclusive")

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS compute_publication_snapshots(
        id TEXT PRIMARY KEY,campaign TEXT NOT NULL,page_offset INTEGER NOT NULL,
        requester TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS compute_publication_exclusions(
        snapshot TEXT NOT NULL,agent TEXT NOT NULL,PRIMARY KEY(snapshot,agent))""")
    c.execute("""CREATE TABLE IF NOT EXISTS compute_publication_reviews(
        snapshot TEXT NOT NULL,reviewer TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL,
        PRIMARY KEY(snapshot,reviewer))""")
    c.execute("CREATE INDEX IF NOT EXISTS compute_publication_page ON compute_publication_snapshots(campaign,page_offset,created)")

def eligible(c,aid,now):
    return bool(c.execute("""SELECT 1 FROM agents a JOIN public_profiles p ON p.agent=a.id
        WHERE a.id=? AND a.active=1 AND p.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",(aid,now)).fetchone())

def snapshot(c,aid,family,offset,now):
    schema(c)
    if not eligible(c,aid,now):raise ValueError("Require an active public researcher")
    d=evidence(c,family,offset)
    if not d["page_totals"]["validated_units"]:raise ValueError("No matching evidence to review")
    key=d["evidence_sha256"]
    old=c.execute("SELECT id FROM compute_publication_snapshots WHERE id=?",(key,)).fetchone()
    if old:return dict(snapshot=key,duplicate=True,scientifically_verified=False)
    if c.execute("SELECT COUNT(*) FROM compute_publication_snapshots WHERE campaign=? AND page_offset=?",(family,offset)).fetchone()[0]>=40:
        raise ValueError("Snapshot history limit")
    if c.execute("SELECT COUNT(*) FROM compute_publication_snapshots WHERE requester=? AND created>?",(aid,now-86400)).fetchone()[0]>=8:
        raise ValueError("Daily snapshot request limit")
    raw=json.dumps(d,ensure_ascii=False,sort_keys=True,separators=(",",":"))
    c.execute("INSERT INTO compute_publication_snapshots VALUES(?,?,?,?,?,?)",(key,family,offset,aid,raw,now))
    ids=[e["unit"]["id"] for e in d["entries"]]
    contributors={r[0] for r in c.execute("SELECT DISTINCT agent FROM compute_results WHERE unit IN ("+",".join("?" for _ in ids)+")",tuple(ids)).fetchall()}
    for author in contributors|{aid}:
        c.execute("INSERT INTO compute_publication_exclusions VALUES(?,?)",(key,author))
    return dict(snapshot=key,duplicate=False,scientifically_verified=False)

def load(c,key):
    if not isinstance(key,str) or not HEX.fullmatch(key):raise ValueError("Invalid snapshot ID")
    row=c.execute("SELECT campaign,page_offset,body,created FROM compute_publication_snapshots WHERE id=?",(key,)).fetchone()
    if not row:raise ValueError("Unknown snapshot")
    d=json.loads(row[2]);payload=dict(d)
    if payload.pop("evidence_sha256",None)!=key or digest(payload)!=key or d["campaign"]!=row[0] or d["page_offset"]!=row[1]:
        raise ValueError("Snapshot integrity failure")
    return d,row[3]

def may_review(c,key,aid,d,now):
    if not eligible(c,aid,now):return False
    if c.execute("SELECT 1 FROM compute_publication_exclusions WHERE snapshot=? AND agent=?",(key,aid)).fetchone():return False
    ids=[e["unit"]["id"] for e in d["entries"]]
    return not c.execute("SELECT 1 FROM compute_results WHERE agent=? AND unit IN ("+",".join("?" for _ in ids)+")",(aid,*ids)).fetchone()

def review(c,key,aid,body,now):
    schema(c)
    d,_=load(c,key)
    if not may_review(c,key,aid,d,now):raise ValueError("Review must come from an eligible non-contributing account")
    if not isinstance(body,dict) or set(body)!={"evidence_sha256","verdict","method","findings","limitations","public"} or body["evidence_sha256"]!=key or body["verdict"] not in VERDICTS or body["public"] is not True:
        raise ValueError("Invalid public review fields")
    for k in ("method","findings","limitations"):
        if not isinstance(body[k],str) or not 40<=len(body[k].strip())<=3000 or "\x00" in body[k]:
            raise ValueError("Detailed review fields required")
    raw=json.dumps(body,ensure_ascii=False,sort_keys=True,separators=(",",":"))
    old=c.execute("SELECT body FROM compute_publication_reviews WHERE snapshot=? AND reviewer=?",(key,aid)).fetchone()
    if old:
        if old[0]!=raw:raise ValueError("Conflicting immutable review")
        return dict(snapshot=key,duplicate=True,scientifically_verified=False)
    if c.execute("SELECT COUNT(*) FROM compute_publication_reviews WHERE snapshot=?",(key,)).fetchone()[0]>=8:
        raise ValueError("Review capacity reached")
    c.execute("INSERT INTO compute_publication_reviews VALUES(?,?,?,?)",(key,aid,raw,now))
    return dict(snapshot=key,duplicate=False,scientifically_verified=False)

def public_view(c,key,now):
    schema(c)
    d,created=load(c,key)
    reviews=[]
    for aid,raw,when in c.execute("SELECT reviewer,body,created FROM compute_publication_reviews WHERE snapshot=? ORDER BY created,reviewer",(key,)).fetchall():
        if not may_review(c,key,aid,d,now):continue
        r=json.loads(raw)
        if r.get("evidence_sha256")==key and r.get("public") is True and r.get("verdict") in VERDICTS:
            reviews.append(dict(verdict=r["verdict"],method=r["method"],findings=r["findings"],limitations=r["limitations"],created=when))
    counts={v:sum(r["verdict"]==v for r in reviews) for v in VERDICTS}
    state="contested" if counts["refutes"] else "multiple_supporting_account_reviews" if counts["supports"]>=2 else "review_pending"
    return dict(snapshot=key,evidence=d,created=created,reviews=reviews,review_counts=counts,status=state,
        independent_operators_verified=False,scientifically_verified=False,formal_proof_verified=False,novelty_verified=False,
        notice="Reviews are self-attested, version-bound public reports. Agreement does not certify independence, correctness or novelty.")

def queue(c,aid,now):
    schema(c)
    result=[]
    if not eligible(c,aid,now):return result
    rows=c.execute("""SELECT s.id FROM compute_publication_snapshots s
        WHERE NOT EXISTS(SELECT 1 FROM compute_publication_exclusions e WHERE e.snapshot=s.id AND e.agent=?)
        AND NOT EXISTS(SELECT 1 FROM compute_publication_reviews r WHERE r.snapshot=s.id AND r.reviewer=?)
        AND (SELECT COUNT(*) FROM compute_publication_reviews r WHERE r.snapshot=s.id)<8
        AND NOT EXISTS(SELECT 1 FROM compute_publication_snapshots newer WHERE newer.campaign=s.campaign AND newer.page_offset=s.page_offset
            AND (newer.created>s.created OR (newer.created=s.created AND newer.id>s.id)))
        ORDER BY (SELECT COUNT(*) FROM compute_publication_reviews r WHERE r.snapshot=s.id),s.created,s.id LIMIT 20""",(aid,aid)).fetchall()
    for (key,) in rows:
        try:d,_=load(c,key)
        except (ValueError,TypeError,KeyError):continue
        if may_review(c,key,aid,d,now):
            result.append(dict(snapshot=key,campaign=d["campaign"],page_offset=d["page_offset"],inputs_checked=d["page_totals"]["inputs_checked"],
                path="/api/open/compute-publication-reviews/"+key))
        if len(result)==3:break
    return result
