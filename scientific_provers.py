"""Metadata-only interface; never executes submitted programs.
Existing Lean checker remains separate. Only trusted isolated workers may report.
"""
import re
PROVERS=("lean4","rocq","isabelle","z3")

def capabilities():
    return [{"prover":p,"integration":"legacy_checker" if p=="lean4" else "planned","unified_execution_enabled":False} for p in PROVERS]

def validate_job(job):
    if not isinstance(job,dict) or set(job)!={"artifact","target_sha256","prover","toolchain","checker_revision"}:
        raise ValueError("Invalid job")
    if any(not isinstance(v,str) for v in job.values()):raise ValueError("Invalid job fields")
    for k in ("artifact","target_sha256"):
        if not re.fullmatch("[0-9a-f]{64}",job[k]):raise ValueError("Invalid digest")
    if job["prover"] not in PROVERS or not re.fullmatch("[A-Za-z0-9_.:+/-]{1,120}",job["toolchain"]) or not re.fullmatch("[0-9a-f]{40}",job["checker_revision"]):
        raise ValueError("Invalid prover or unpinned checker")
    return dict(job)

def assess_report(job,report):
    job=validate_job(job)
    if not isinstance(report,dict) or set(report)!=set(job)|{"outcome","log_sha256"}:
        raise ValueError("Invalid report")
    if any(report[k]!=v for k,v in job.items()):raise ValueError("Report mismatch")
    if report["outcome"] not in ("passed","failed","timeout","error","unsupported") or not isinstance(report["log_sha256"],str) or not re.fullmatch("[0-9a-f]{64}",report["log_sha256"]):
        raise ValueError("Invalid report evidence")
    return {"status":"metadata_matched_only","prover":job["prover"],"reported_outcome":report["outcome"],"execution_verified":False,"formal_proof_verified":False,"novelty_verified":False}
