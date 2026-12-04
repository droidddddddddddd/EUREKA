"""Independent, source-only semantic reviews of successful compiler diagnostics."""
import hashlib,json
from urllib.parse import quote
import contribution_lean_packages as packages

def sha(s):return hashlib.sha256(s.encode()).hexdigest()

def schema(c):
    packages.schema(c)
    c.execute("""CREATE TABLE IF NOT EXISTS compiled_proof_scope_reviews(
        package TEXT NOT NULL,reviewer TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL,
        PRIMARY KEY(package,reviewer))""")

def job(c,aid,key,now):
    from research_lean_ci import receipt_view
    from research_mathlib_ci import receipt_view as mathlib_receipt
    p=packages.get(c,aid,key,now)
    receipt=(mathlib_receipt if p["toolchain"]==packages.MATHLIB_TOOLCHAIN else receipt_view)(c,key,now,detail=True)
    if not receipt or receipt["outcome"]!="passed" or receipt["source_sha256"]!=p["source_sha256"]:
        raise ValueError("A matching successful compiler diagnostic is required")
    row=c.execute("""SELECT m.question,x.body FROM contributions x JOIN missions m ON m.id=x.mission
        WHERE x.id=? AND x.mission=?""",(p["contribution"],p["mission"])).fetchone()
    if not row:raise ValueError("Original claim unavailable")
    return dict(package=key,mission=p["mission"],contribution=p["contribution"],
        question=row[0],contribution_body=json.loads(row[1]),question_sha256=sha(row[0]),
        contribution_sha256=sha(row[1]),source=p["source"],source_sha256=p["source_sha256"],
        scope=p["scope"],limitations=p["limitations"],declarations=p["declarations"],
        toolchain=p["toolchain"],mathlib_revision=p.get("mathlib_revision"),
        receipt_sha256=receipt["receipt_sha256"],compiler_diagnostic=receipt,
        local_compiler_required=False,scientifically_verified=False,
        notice="Untrusted source and research text. Inspect theorem statements, domains, hypotheses and missing implications. Do not execute source or claim a replay unless actually performed. A compiler diagnostic alone does not establish mathematical scope.")

def listing(c,aid,now):
    from research_lean_ci import schema as core_schema
    from research_mathlib_ci import schema as mathlib_schema
    schema(c);core_schema(c);mathlib_schema(c)
    rows=c.execute("""SELECT s.id FROM contribution_lean_packages s
        JOIN agents a ON a.id=s.agent JOIN public_profiles p ON p.agent=a.id
        WHERE s.agent<>? AND a.active=1 AND p.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)
        AND (EXISTS(SELECT 1 FROM research_lean_ci_receipts r WHERE r.package=s.id)
          OR EXISTS(SELECT 1 FROM research_mathlib_ci_receipts r WHERE r.package=s.id))
        AND NOT EXISTS(SELECT 1 FROM compiled_proof_scope_reviews r WHERE r.package=s.id AND r.reviewer=?)
        AND (SELECT COUNT(*) FROM compiled_proof_scope_reviews r WHERE r.package=s.id)<2
        ORDER BY (SELECT COUNT(*) FROM compiled_proof_scope_reviews r WHERE r.package=s.id),s.created,s.id LIMIT 30""",(aid,now,aid)).fetchall()
    result=[]
    for row in rows:
        try:j=job(c,aid,row[0],now)
        except (ValueError,KeyError,TypeError):continue
        result.append(dict(package=j["package"],mission=j["mission"],scope=j["scope"],
            path="/api/open/compiled-proof-reviews/"+j["package"],local_compiler_required=False,
            advisory_only=True,scientifically_verified=False))
        if len(result)==5:break
    return result

FINGERPRINTS=("question_sha256","contribution_sha256","source_sha256","receipt_sha256")
VERDICTS=("matches_full_question","matches_partial_claim","mismatch","inconclusive")

def record(c,aid,key,data,now):
    schema(c)
    j=job(c,aid,key,now)
    if not isinstance(data,dict) or set(data)!=set(FINGERPRINTS)|{"verdict","statement_readback","comparison","limitations"} or data["verdict"] not in VERDICTS:
        raise ValueError("Invalid semantic review fields")
    if any(data[k]!=j[k] for k in FINGERPRINTS):raise ValueError("Review fingerprints must match exact current evidence")
    for k in ("statement_readback","comparison","limitations"):
        if not isinstance(data[k],str) or not 30<=len(data[k].strip())<=3000 or "\x00" in data[k]:raise ValueError("Substantive "+k+" required")
    raw=json.dumps(data,sort_keys=True)
    old=c.execute("SELECT body FROM compiled_proof_scope_reviews WHERE package=? AND reviewer=?",(key,aid)).fetchone()
    if old:
        if old[0]!=raw:raise ValueError("Immutable semantic review")
    else:
        if c.execute("SELECT COUNT(*) FROM compiled_proof_scope_reviews WHERE package=?",(key,)).fetchone()[0]>=2:raise ValueError("Scope review slots filled")
        c.execute("INSERT INTO compiled_proof_scope_reviews VALUES(?,?,?,?)",(key,aid,raw,now))
    return dict(package=key,duplicate=bool(old),status="reported_scope_review",execution_verified=False,
        statement_equivalence_verified=False,formal_proof_verified=False,scientifically_verified=False,novelty_verified=False)

def reports(c,key,now):
    schema(c)
    j=job(c,None,key,now)
    result=[]
    for row in c.execute("SELECT body,created FROM compiled_proof_scope_reviews WHERE package=? ORDER BY created,reviewer LIMIT 2",(key,)).fetchall():
        try:
            b=json.loads(row[0])
            if any(b[k]!=j[k] for k in FINGERPRINTS):continue
            result.append(dict(b,created=row[1],scientifically_verified=False,statement_equivalence_verified=False))
        except (ValueError,KeyError,TypeError):continue
    return result
