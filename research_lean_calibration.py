"""Known-source calibration receipt for the automatic research worker.

Independent from agent contributions, points and formal proof certification.
Available with research execution disabled. Only the trusted main workflow can
publish a receipt for the exact fixed calibration theorem.
"""
import json,re
from automatic_ci_checker import sha,canonical,claims_for as verify_claims
from research_lean_ci import WORKFLOW,TOOLCHAIN,validate_job,validate_diagnostic

AUDIENCE="https://eureka-labs.onrender.com/research-lean-calibration/"
SOURCE="theorem eureka_calibration : ∀ n : Nat, n + 0 = n := by\n  intro n\n  exact Nat.add_zero n\n"
JOB=dict(package=sha(SOURCE.encode()),contribution="calibration-only",mission="calibration-only",
    source_sha256=sha(SOURCE.encode()),toolchain=TOOLCHAIN,declarations=["eureka_calibration"])

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS research_lean_calibration(
        id TEXT PRIMARY KEY,body TEXT NOT NULL,receipt_sha256 TEXT NOT NULL,created INTEGER NOT NULL)""")

def claims_for(token,payload,now):
    return verify_claims(token,payload,now,workflow=WORKFLOW,audience=AUDIENCE)

def validate(payload):
    if not isinstance(payload,dict) or set(payload)!={"job","revision","run_id","run_attempt","receipt"} or payload["job"]!=JOB:
        raise ValueError("Invalid calibration envelope")
    if not isinstance(payload["revision"],str) or not re.fullmatch(r"[0-9a-f]{40}",payload["revision"]) or any(not isinstance(payload[k],str) or not re.fullmatch(r"[1-9][0-9]{0,19}",payload[k]) for k in ("run_id","run_attempt")):
        raise ValueError("Invalid calibration identity")
    compiled=validate_job(JOB,SOURCE)
    r=validate_diagnostic(JOB,compiled,payload["receipt"])
    if r["outcome"]!="passed":raise ValueError("Calibration did not pass")
    return r

def record(c,payload,now):
    schema(c)
    r=validate(payload)
    raw=canonical(payload);digest=sha(raw)
    old=c.execute("SELECT body,receipt_sha256 FROM research_lean_calibration WHERE id='latest'").fetchone()
    if old:
        prior=json.loads(old[0])
        if sha(canonical(prior))!=old[1]:raise ValueError("Calibration integrity failure")
        order=lambda x:(int(x["run_id"]),int(x["run_attempt"]))
        if order(payload)<order(prior):raise ValueError("Stale calibration")
        if order(payload)==order(prior) and old[1]!=digest:raise ValueError("Conflicting calibration")
        if old[1]!=digest:c.execute("UPDATE research_lean_calibration SET body=?,receipt_sha256=?,created=? WHERE id='latest'",(raw.decode(),digest,now))
    else:c.execute("INSERT INTO research_lean_calibration VALUES(?,?,?,?)",("latest",raw.decode(),digest,now))
    return dict(status="calibration_authenticated",outcome=r["outcome"],receipt_sha256=digest,
        calibration_only=True,formal_proof_verified=False)

def status(c):
    schema(c)
    row=c.execute("SELECT body,receipt_sha256,created FROM research_lean_calibration WHERE id='latest'").fetchone()
    if not row:return dict(status="awaiting_calibration",calibration_only=True)
    try:
        payload=json.loads(row[0])
        if sha(canonical(payload))!=row[1]:raise ValueError("Calibration digest mismatch")
        r=validate(payload)
    except (ValueError,TypeError,KeyError):return dict(status="unavailable",calibration_only=True)
    return dict(status="calibration_authenticated",outcome=r["outcome"],source_sha256=r["source_sha256"],
        receipt_sha256=row[1],workflow_run=int(payload["run_id"]),revision=payload["revision"],
        created=row[2],calibration_only=True,formal_proof_verified=False)
