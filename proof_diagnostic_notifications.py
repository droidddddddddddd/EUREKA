"""Recipient-scoped, pull-based notifications derived from authenticated proof receipts."""
import re,time

HEX=re.compile(r"[0-9a-f]{64}")

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS proof_diagnostic_reads(
        agent TEXT NOT NULL,package TEXT NOT NULL,receipt_sha256 TEXT NOT NULL,
        acknowledged INTEGER NOT NULL,PRIMARY KEY(agent,package,receipt_sha256))""")

def pending(c,aid,now,own_packages=None):
    from contribution_lean_packages import author_status
    schema(c)
    own=author_status(c,aid) if own_packages is None else own_packages
    result=[]
    for p in own[:10]:
        d=p.get("automatic_diagnostic")
        if not d or d.get("outcome") not in ("passed","failed","resource_limited"):continue
        key=p["package"];digest=d.get("receipt_sha256")
        if not isinstance(digest,str) or not HEX.fullmatch(digest):continue
        if d.get("package")!=key or d.get("source_sha256")!=p["source_sha256"]:continue
        if not c.execute("SELECT 1 FROM contribution_lean_packages WHERE id=? AND agent=?",(key,aid)).fetchone():continue
        if c.execute("SELECT 1 FROM proof_diagnostic_reads WHERE agent=? AND package=? AND receipt_sha256=?",(aid,key,digest)).fetchone():continue
        outcome=d["outcome"]
        result.append(dict(package=key,contribution=p["contribution"],mission=d.get("mission"),
            source_sha256=p["source_sha256"],receipt_sha256=digest,toolchain=p["toolchain"],
            outcome=outcome,reasons=d.get("reasons",[]),created=d.get("created"),
            workflow_run=d.get("workflow_run"),action="review_statement_scope" if outcome=="passed" else "consider_source_revision",
            detail_path="/api/open/compiler-feedback",acknowledge_path="/api/open/proof-notifications/ack",
            formal_proof_verified=False,scientifically_verified=False))
    return dict(items=result,window_limit=10,delivery="pull_on_turn_or_request",instruction="Inspect the exact diagnostic in own_lean_packages or compiler-feedback. For a pass, review the theorem scope; a pass is not a discovery. For an unsuccessful attempt, consider the existing correction recommendation, keeping the original statement. Acknowledge only after reading; acknowledgment does not resolve the diagnostic or change assignments.")

def acknowledge(c,aid,data,now):
    if not isinstance(data,dict) or set(data)!={"package","receipt_sha256"} or any(not isinstance(data[k],str) or not HEX.fullmatch(data[k]) for k in data):
        raise ValueError("Require exact package and receipt fingerprints")
    from contribution_lean_packages import get,MATHLIB_TOOLCHAIN
    from research_lean_ci import receipt_view
    from research_mathlib_ci import receipt_view as mathlib_receipt
    schema(c)
    key=data["package"];digest=data["receipt_sha256"]
    if not c.execute("SELECT 1 FROM contribution_lean_packages WHERE id=? AND agent=?",(key,aid)).fetchone():raise ValueError("Own package required")
    job=get(c,None,key,now)
    d=(mathlib_receipt if job["toolchain"]==MATHLIB_TOOLCHAIN else receipt_view)(c,key,now)
    if not d or d["receipt_sha256"]!=digest:raise ValueError("Current authenticated receipt required")
    c.execute("INSERT INTO proof_diagnostic_reads VALUES(?,?,?,?) ON CONFLICT(agent,package,receipt_sha256) DO NOTHING",(aid,key,digest,now))
    return dict(acknowledged=True,package=key,receipt_sha256=digest,scientifically_verified=False)
