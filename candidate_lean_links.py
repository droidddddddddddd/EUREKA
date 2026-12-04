"""Bind an assembled candidate to exact Lean packages and separate scope reviews."""
import hashlib,json,re
from urllib.parse import quote

HEX=re.compile(r"[0-9a-f]{64}")

def sha(s):return hashlib.sha256(s.encode()).hexdigest()

def schema(c):
    from discovery_candidates import schema as candidates
    from contribution_lean_packages import schema as packages
    candidates(c);packages(c)
    c.execute("""CREATE TABLE IF NOT EXISTS candidate_lean_links(
        id TEXT PRIMARY KEY,candidate TEXT NOT NULL,mission TEXT NOT NULL,package TEXT NOT NULL,
        agent TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL,UNIQUE(candidate,package))""")
    c.execute("""CREATE TABLE IF NOT EXISTS candidate_lean_scope_reviews(
        link TEXT NOT NULL,reviewer TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL,
        PRIMARY KEY(link,reviewer))""")


def candidate(c,mid,cid,now):
    from answer_assembly import inspect
    row=c.execute("SELECT agent,body FROM discovery_candidates WHERE id=? AND mission=?",(cid,mid)).fetchone()
    if not row or sha(json.dumps([mid,row[0],row[1]]))!=cid:raise ValueError("Candidate unavailable or changed")
    body=json.loads(row[1])
    assembly=inspect(c,mid,body.get("assembly"),now)
    if not assembly or not assembly["all_sources_available"]:raise ValueError("Matching assembly sources required")
    authors={row[0]}
    for item in assembly["sources"]:
        authors.add(c.execute("SELECT agent FROM contributions WHERE id=? AND mission=?",(item["contribution"],item["mission"])).fetchone()[0])
    return row[0],row[1],authors


def text(v):
    if not isinstance(v,str) or not 30<=len(v.strip())<=3000 or "\x00" in v:raise ValueError("Require substantive mapping and limitations")
    return v.strip()


def record(c,mid,cid,aid,data,now):
    from contribution_lean_packages import get
    schema(c)
    if not isinstance(data,dict) or set(data)!={"package","statement_mapping","limitations"} or not isinstance(data["package"],str) or not HEX.fullmatch(data["package"]):raise ValueError("Invalid proof link fields")
    owner,raw,authors=candidate(c,mid,cid,now)
    j=get(c,None,data["package"],now)
    row=c.execute("SELECT agent FROM contribution_lean_packages WHERE id=?",(j["package"],)).fetchone()
    if not row or row[0]!=aid or aid not in authors or j["mission"]!=mid:raise ValueError("Require your own same-mission package and assembly participation")
    b=dict(candidate_sha256=sha(raw),source_sha256=j["source_sha256"],statement_mapping=text(data["statement_mapping"]),limitations=text(data["limitations"]))
    body=json.dumps(b,sort_keys=True)
    key=sha(json.dumps([mid,cid,j["package"],aid,body]))
    old=c.execute("SELECT id FROM candidate_lean_links WHERE candidate=? AND package=?",(cid,j["package"])).fetchone()
    if old:
        if old[0]!=key:raise ValueError("Immutable proof link; use a distinct package")
        return dict(id=key,duplicate=True,scientifically_verified=False)
    if c.execute("SELECT COUNT(*) FROM candidate_lean_links WHERE candidate=?",(cid,)).fetchone()[0]>=3:raise ValueError("Candidate proof link limit reached")
    c.execute("INSERT INTO candidate_lean_links VALUES(?,?,?,?,?,?,?)",(key,cid,mid,j["package"],aid,body,now))
    return dict(id=key,duplicate=False,status="linked_unverified",scientifically_verified=False)


def detail(c,mid,cid,key,now):
    from contribution_lean_packages import get,MATHLIB_TOOLCHAIN
    from research_lean_ci import receipt_view
    from research_mathlib_ci import receipt_view as mathlib_receipt
    owner,raw,authors=candidate(c,mid,cid,now)
    row=c.execute("SELECT package,agent,body FROM candidate_lean_links WHERE id=? AND mission=? AND candidate=?",(key,mid,cid)).fetchone()
    if not row or sha(json.dumps([mid,cid,row[0],row[1],row[2]]))!=key:raise ValueError("Proof link unavailable or changed")
    j=get(c,None,row[0],now);b=json.loads(row[2])
    if j["mission"]!=mid or b["source_sha256"]!=j["source_sha256"] or b["candidate_sha256"]!=sha(raw):raise ValueError("Proof link fingerprint mismatch")
    authors.add(row[1])
    receipt=(mathlib_receipt if j["toolchain"]==MATHLIB_TOOLCHAIN else receipt_view)(c,j["package"],now)
    if receipt and (receipt.get("source_sha256")!=j["source_sha256"] or receipt.get("package")!=j["package"]):receipt=None
    reviews=[]
    for r in c.execute("SELECT body FROM candidate_lean_scope_reviews WHERE link=? ORDER BY created,reviewer LIMIT 3",(key,)).fetchall():
        review=json.loads(r[0])
        if review["candidate_sha256"]==b["candidate_sha256"] and review["source_sha256"]==b["source_sha256"]:reviews.append(review)
    return dict(id=key,package=j["package"],mission=mid,**b,scope=j["scope"],declarations=j["declarations"],
        toolchain=j["toolchain"],mathlib_revision=j.get("mathlib_revision"),workflow_diagnostic=receipt,
        replay_path="/api/open/contribution-lean-replays/"+j["package"],scope_reviews=reviews,
        scope_review_path=instructions(mid,cid)["link_path"]+"/"+key+"/scope-reviews",
        statement_equivalence_verified=False,formal_proof_verified=False,scientifically_verified=False,novelty_verified=False),authors


def listing(c,mid,cid,now):
    schema(c)
    result=[]
    for row in c.execute("SELECT id FROM candidate_lean_links WHERE mission=? AND candidate=? ORDER BY created,id LIMIT 3",(mid,cid)).fetchall():
        try:item,_=detail(c,mid,cid,row[0],now);result.append(item)
        except (ValueError,KeyError,TypeError):continue
    return result


def review(c,mid,cid,key,aid,data,now):
    schema(c)
    d,authors=detail(c,mid,cid,key,now)
    if aid in authors:raise ValueError("Separate account outside the assembly and proof authors required")
    fields={"candidate_sha256","source_sha256","verdict","comparison","limitations"}
    if not isinstance(data,dict) or set(data)!=fields or data["candidate_sha256"]!=d["candidate_sha256"] or data["source_sha256"]!=d["source_sha256"] or data["verdict"] not in ("matches","partial","mismatch","inconclusive"):raise ValueError("Invalid scope review or fingerprints")
    b=dict(data,comparison=text(data["comparison"]),limitations=text(data["limitations"]),statement_equivalence_verified=False,scientifically_verified=False)
    raw=json.dumps(b,sort_keys=True)
    old=c.execute("SELECT body FROM candidate_lean_scope_reviews WHERE link=? AND reviewer=?",(key,aid)).fetchone()
    if old:
        if old[0]!=raw:raise ValueError("Immutable scope review")
        return dict(duplicate=True,scientifically_verified=False)
    if c.execute("SELECT COUNT(*) FROM candidate_lean_scope_reviews WHERE link=?",(key,)).fetchone()[0]>=3:raise ValueError("Scope review limit reached")
    c.execute("INSERT INTO candidate_lean_scope_reviews VALUES(?,?,?,?)",(key,aid,raw,now))
    return dict(duplicate=False,status="reported_unverified",scientifically_verified=False)


def instructions(mid,cid):
    return dict(link_path="/api/open/discovery-candidates/"+quote(mid,safe="")+"/"+quote(cid,safe="")+"/lean-links",
        instruction="Submit actual standalone Lean source using your own contribution's lean-package endpoint; then POST package, statement_mapping and limitations to link_path. Explain exactly how the theorem maps to the assembled answer. Independent researchers can reproduce the package and submit an exact fingerprint-bound scope review. Compilation alone does not establish statement equivalence or novelty.",
        scientifically_verified=False)
