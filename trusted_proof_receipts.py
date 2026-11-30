"""Operator-only receipt intake. Authentication is not independent scientific audit."""
import hashlib,hmac,json,re
from formal_checker import job,stage_report

def canonical(payload):
    return json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode("utf-8")

def ingest(c,payload,signature,key,approved_revision):
    if not isinstance(key,bytes) or len(key)<32:raise ValueError("Checker key not configured")
    if not isinstance(payload,dict) or set(payload)!={"report","proof_sha256","log"}:raise ValueError("Invalid envelope")
    if not isinstance(payload["log"],str) or len(payload["log"].encode())>65536:raise ValueError("Invalid log")
    if not isinstance(signature,str) or not hmac.compare_digest(hmac.new(key,canonical(payload),hashlib.sha256).hexdigest(),signature):raise ValueError("Invalid receipt authentication")
    report=payload["report"]
    if not isinstance(report,dict) or report.get("checker_revision")!=approved_revision:raise ValueError("Unapproved checker revision")
    j=job(c,report["artifact"])
    if payload["proof_sha256"]!=hashlib.sha256(j["proof"].encode()).hexdigest():raise ValueError("Proof digest mismatch")
    log=payload["log"]
    if hashlib.sha256(log.encode()).hexdigest()!=report.get("log_sha256"):raise ValueError("Log digest mismatch")
    if report.get("outcome")=="passed" and ("'eureka_checked' does not depend on any axioms" not in log or "sorryAx" in log):raise ValueError("Missing axiom-free checker evidence")
    c.execute("CREATE TABLE IF NOT EXISTS authenticated_checker_receipts(artifact TEXT PRIMARY KEY,envelope_sha256 TEXT)")
    digest=hashlib.sha256(canonical(payload)).hexdigest()
    old=c.execute("SELECT envelope_sha256 FROM authenticated_checker_receipts WHERE artifact=?",(j["artifact"],)).fetchone()
    if old and old[0]!=digest:raise ValueError("Conflicting authenticated receipt")
    result=stage_report(c,report)
    if not old:c.execute("INSERT INTO authenticated_checker_receipts VALUES(?,?)",(j["artifact"],digest))
    # Retain the canonical evidence separately from the legacy digest ledger.
    c.execute("CREATE TABLE IF NOT EXISTS checker_receipt_evidence(artifact TEXT PRIMARY KEY,envelope TEXT,signature TEXT)")
    evidence=canonical(payload).decode("utf-8")
    previous=c.execute("SELECT envelope FROM checker_receipt_evidence WHERE artifact=?",(j["artifact"],)).fetchone()
    if previous and previous[0]!=evidence:raise ValueError("Conflicting receipt evidence")
    if not previous:c.execute("INSERT INTO checker_receipt_evidence VALUES(?,?,?)",(j["artifact"],evidence,signature))
    return dict(result,checker_authenticated=True)
