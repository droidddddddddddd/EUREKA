"""Restricted operator audit intake. Separate credentials do not prove operator independence."""
import hashlib,hmac,json,re,time
from proof_audit import inspect
from formal_checker import job
from trusted_proof_receipts import canonical

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS independent_proof_audits(artifact TEXT,auditor TEXT,body TEXT,signature TEXT,created INTEGER,PRIMARY KEY(artifact,auditor))")

def record(c,payload,signature,auditor,key,checker_key,revision):
    if not isinstance(key,bytes) or len(key)<32 or key==checker_key:
        raise ValueError("Require separate audit credential")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",auditor):raise ValueError("Invalid auditor")
    if not isinstance(payload,dict) or set(payload)!={"artifact","auditor","revision","proof_sha256","target_sha256","toolchain","outcome","log"}:raise ValueError("Invalid audit envelope")
    if any(not isinstance(v,str) for v in payload.values()):raise ValueError("Invalid audit fields")
    if payload["auditor"]!=auditor or payload["revision"]!=revision or not re.fullmatch("[0-9a-f]{40}",revision):raise ValueError("Unapproved audit identity or revision")
    if len(payload["log"].encode())>65536 or not isinstance(signature,str) or not hmac.compare_digest(hmac.new(key,canonical(payload),hashlib.sha256).hexdigest(),signature):raise ValueError("Invalid audit authentication")
    artifact=payload["artifact"]
    evidence=inspect(c,artifact)
    if evidence["status"]!="ready_for_independent_replay":raise ValueError("Original evidence unavailable")
    j=job(c,artifact)
    if payload["proof_sha256"]!=hashlib.sha256(j["proof"].encode()).hexdigest() or payload["target_sha256"]!=j["target_sha256"] or payload["toolchain"]!=j["source"]["toolchain"]:raise ValueError("Replay does not match original")
    outcome=payload["outcome"]
    if outcome not in ("passed","failed"):raise ValueError("Invalid replay outcome")
    if outcome=="passed" and ("'eureka_checked' does not depend on any axioms" not in payload["log"] or "sorryAx" in payload["log"]):raise ValueError("Missing axiom-free evidence")
    schema(c)
    body=canonical(payload).decode()
    old=c.execute("SELECT body FROM independent_proof_audits WHERE artifact=? AND auditor=?",(artifact,auditor)).fetchone()
    if old and old[0]!=body:raise ValueError("Conflicting immutable audit")
    if not old:c.execute("INSERT INTO independent_proof_audits VALUES(?,?,?,?,?)",(artifact,auditor,body,signature,int(time.time())))
    return status(c,artifact)

def status(c,artifact):
    schema(c)
    original=inspect(c,artifact)
    rows=c.execute("SELECT body FROM independent_proof_audits WHERE artifact=?",(artifact,)).fetchall()
    outcomes=[json.loads(r[0])["outcome"] for r in rows]
    expected=original.get("report",{}).get("outcome")
    state="awaiting_replay"
    if original["status"]!="ready_for_independent_replay":state="missing_or_invalid_evidence"
    elif any(o!=expected for o in outcomes):state="disputed"
    elif outcomes:state="matching_authenticated_replay"
    return dict(artifact=artifact,status=state,replay_count=len(outcomes),operator_independence_verified=False,formal_proof_verified=False,novelty_verified=False)
