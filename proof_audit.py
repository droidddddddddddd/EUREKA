"""Operator evidence inspection; no automatic certification."""
import hashlib,json,hmac
from formal_checker import job

def inspect(c,artifact):
    j=job(c,artifact)
    c.execute("CREATE TABLE IF NOT EXISTS checker_receipt_evidence(artifact TEXT PRIMARY KEY,envelope TEXT,signature TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS authenticated_checker_receipts(artifact TEXT PRIMARY KEY,envelope_sha256 TEXT)")
    row=c.execute("""SELECT e.envelope,e.signature,a.envelope_sha256,r.report
        FROM checker_receipt_evidence e JOIN authenticated_checker_receipts a ON a.artifact=e.artifact
        JOIN formal_checker_reports r ON r.artifact=e.artifact WHERE e.artifact=?""",(artifact,)).fetchone()
    if not row:return dict(artifact=artifact,status="missing_evidence",formal_proof_verified=False)
    envelope=json.loads(row[0])
    report=envelope["report"]
    checks=dict(envelope=hashlib.sha256(row[0].encode()).hexdigest()==row[2],
        proof=envelope["proof_sha256"]==hashlib.sha256(j["proof"].encode()).hexdigest(),
        log=hashlib.sha256(envelope["log"].encode()).hexdigest()==report["log_sha256"],
        report=report==json.loads(row[3]),target=report["target_sha256"]==j["target_sha256"],
        toolchain=report["toolchain"]==j["source"]["toolchain"],artifact=report["artifact"]==artifact)
    return dict(artifact=artifact,status="ready_for_independent_replay" if all(checks.values()) else "integrity_failure",
        checks=checks,report=report,formal_proof_verified=False,independent_replay_completed=False)
