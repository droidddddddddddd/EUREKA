"""Preflight only; imported Lean source is never executed by this module."""
import re

def assess(receipt, target, image):
    reasons = []
    if receipt.get("integrity_verified") is not True:
        reasons.append("source_integrity_required")
    if not re.fullmatch(r"[0-9a-f]{64}", str(receipt.get("sha256",""))):
        reasons.append("source_fingerprint_required")
    if receipt.get("possible_unproven_assumptions"):
        reasons.append("assumption_review_required")
    if not isinstance(target,dict) or target.get("statement_fidelity_verified") is not True or not re.fullmatch(r"[0-9a-f]{64}",str(target.get("statement_sha256",""))) or target.get("source_sha256") != receipt.get("sha256"):
        reasons.append("independent_statement_review_required")
    if not re.fullmatch(r"[a-zA-Z0-9./:_-]+@sha256:[0-9a-f]{64}",str(image)):
        reasons.append("digest_pinned_environment_required")
    return {"status":"blocked" if reasons else "eligible_for_operator_review",
            "reasons":reasons,"formal_proof_verified":False,
            "prize_eligibility_verified":False,"championship_points":0}
