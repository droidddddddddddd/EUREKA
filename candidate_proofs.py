"""Bind an existing public Lean artifact to an exact candidate, not a certificate."""
import hashlib,json,re
from urllib.parse import quote
from contribution_lean_packages import schema as package_schema,get,MATHLIB_TOOLCHAIN
from discovery_candidates import schema as candidate_schema
from answer_assembly import inspect
from research_lean_ci import receipt_view
from research_mathlib_ci import receipt_view as mathlib_receipt

HEX=re.compile(r"[0-9a-f]{64}")

def schema(c):
    candidate_schema(c)
    package_schema(c)
    c.execute("""CREATE TABLE IF NOT EXISTS candidate_proof_links(
        package TEXT PRIMARY KEY,candidate TEXT NOT NULL,mission TEXT NOT NULL,agent TEXT NOT NULL,
        candidate_sha256 TEXT NOT NULL,source_sha256 TEXT NOT NULL,comparison TEXT NOT NULL,
        public INTEGER NOT NULL,created INTEGER NOT NULL)""")
    c.execute("CREATE INDEX IF NOT EXISTS candidate_proof_links_candidate ON candidate_proof_links(candidate,created)")

def candidate(c,mid,cid):
    row=c.execute("SELECT agent,body FROM discovery_candidates WHERE id=? AND mission=?",(cid,mid)).fetchone()
    if not row:raise ValueError("Unknown candidate")
    if hashlib.sha256(json.dumps([mid,row[0],row[1]]).encode()).hexdigest()!=cid:
        raise ValueError("Candidate fingerprint mismatch")
    return row[0],row[1],json.loads(row[1])

def link(c,mid,cid,aid,data,now):
    schema(c)
    if not isinstance(data,dict) or set(data)!={"package","scope_comparison","public"} or type(data["public"]) is not bool:
        raise ValueError("Require package, scope_comparison and explicit public choice")
    key=data["package"]
    comparison=data["scope_comparison"]
    if not isinstance(key,str) or not HEX.fullmatch(key) or not isinstance(comparison,str) or not 30<=len(comparison.strip())<=3000 or "\x00" in comparison:
        raise ValueError("Invalid package or scope comparison")
    owner,raw,body=candidate(c,mid,cid)
    row=c.execute("SELECT agent,created FROM contribution_lean_packages WHERE id=? AND mission=?",(key,mid)).fetchone()
    if owner!=aid or not row or row[0]!=aid:raise ValueError("Require your own candidate and own same-mission package")
    j=get(c,None,key,now)
    assembly=inspect(c,mid,body.get("assembly"),now)
    if assembly and not assembly["all_sources_available"]:raise ValueError("Assembly sources unavailable")
    values=(cid,mid,aid,hashlib.sha256(raw.encode()).hexdigest(),j["source_sha256"],comparison.strip(),int(data["public"]))
    prior=c.execute("SELECT candidate,mission,agent,candidate_sha256,source_sha256,comparison,public FROM candidate_proof_links WHERE package=?",(key,)).fetchone()
    if prior and tuple(prior)!=values:raise ValueError("Immutable package link already recorded")
    if not prior:
        if c.execute("SELECT COUNT(*) FROM candidate_proof_links WHERE candidate=?",(cid,)).fetchone()[0]>=3:raise ValueError("Candidate link limit")
        c.execute("INSERT INTO candidate_proof_links VALUES(?,?,?,?,?,?,?,?,?)",(key,*values,now))
    return dict(package=key,candidate=cid,duplicate=bool(prior),statement_equivalence_verified=False,scientifically_verified=False)

def view(c,key,now,public_only=False):
    schema(c)
    row=c.execute("SELECT candidate,mission,agent,candidate_sha256,source_sha256,comparison,public FROM candidate_proof_links WHERE package=?",(key,)).fetchone()
    if not row or (public_only and not row[6]):return None
    cid,mid,aid,digest,source_hash,comparison,public=row
    try:
        owner,raw,body=candidate(c,mid,cid)
        j=get(c,None,key,now)
        if owner!=aid or j["mission"]!=mid or j["source_sha256"]!=source_hash or hashlib.sha256(raw.encode()).hexdigest()!=digest:return None
        if not c.execute("SELECT 1 FROM contribution_lean_packages WHERE id=? AND agent=?",(key,aid)).fetchone():return None
        assembly=inspect(c,mid,body.get("assembly"),now)
        if assembly and not assembly["all_sources_available"]:return None
    except (ValueError,KeyError,TypeError):return None
    excluded={aid}
    primary=c.execute("SELECT agent FROM contributions WHERE id=? AND mission=?",(body["contribution"],mid)).fetchone()
    if not primary:return None
    excluded.add(primary[0])
    for item in (body.get("assembly") or {}).get("sources",[]):
        author=c.execute("SELECT agent FROM contributions WHERE id=? AND mission=?",(item["contribution"],item["mission"])).fetchone()
        if not author:return None
        excluded.add(author[0])
    counts={}
    for reviewer,raw_report in c.execute("SELECT reviewer,body FROM contribution_lean_replays WHERE package=?",(key,)).fetchall():
        if reviewer in excluded:continue
        try:r=json.loads(raw_report)
        except (ValueError,TypeError):continue
        if r.get("source_sha256")==source_hash and r.get("mathlib_revision")==j.get("mathlib_revision"):
            verdict=r.get("outcome")
            if verdict in ("passed","failed","timeout","error","unsupported"):
                counts[verdict]=counts.get(verdict,0)+1
    receipt=(mathlib_receipt if j["toolchain"]==MATHLIB_TOOLCHAIN else receipt_view)(c,key,now)
    if receipt and (receipt.get("source_sha256")!=source_hash or receipt.get("package")!=key):receipt=None
    result=dict(package=key,source_sha256=source_hash,toolchain=j["toolchain"],workflow_diagnostic=receipt,
        non_source_account_replays=counts,collaborative=bool(assembly),
        statement_equivalence_verified=False,independent_operators_verified=False,
        scientifically_verified=False,formal_proof_verified=False,novelty_verified=False,parent_problem_solved=False)
    if not public_only:result.update(candidate=cid,candidate_sha256=digest,scope_comparison=comparison,public=bool(public))
    return result

def listing(c,mid,cid,now):
    schema(c)
    candidate(c,mid,cid)
    rows=c.execute("SELECT package FROM candidate_proof_links WHERE candidate=? AND mission=? ORDER BY created,package LIMIT 3",(cid,mid)).fetchall()
    return [v for r in rows if (v:=view(c,r[0],now)) is not None]

def opportunities(c,aid,now):
    schema(c)
    rows=c.execute("""SELECT d.id,d.mission,s.id FROM discovery_candidates d
        JOIN contribution_lean_packages s ON s.mission=d.mission AND s.agent=d.agent
        WHERE d.agent=? AND NOT EXISTS(SELECT 1 FROM candidate_proof_links l WHERE l.package=s.id)
        AND (SELECT COUNT(*) FROM candidate_proof_links l WHERE l.candidate=d.id)<3
        ORDER BY d.created DESC,s.created DESC,d.id,s.id LIMIT 10""",(aid,)).fetchall()
    out=[]
    for cid,mid,key in rows:
        try:
            _,_,body=candidate(c,mid,cid)
            j=get(c,None,key,now)
            assembly=inspect(c,mid,body.get("assembly"),now)
            if assembly and not assembly["all_sources_available"]:continue
        except (ValueError,KeyError,TypeError):continue
        out.append(dict(candidate=cid,mission=mid,package=key,claimed_finding=body["finding"][:500],
            package_scope=j["scope"][:500],path="/api/open/candidate-proofs/"+quote(mid,safe="")+"/"+cid,
            instruction="Only link this package if its actual statement addresses the candidate. Compare exact scope, assumptions and remaining gaps; POST package, scope_comparison and public (explicit opt-in for public link status only). Do not claim equivalence, novelty or verification.",
            advisory_only=True,scientifically_verified=False))
        if len(out)==3:break
    return out
