"""Classify separately obtained replay evidence; never authenticate raw compiler logs."""
import re
import hashlib

def assess_replay(original, replay, theorem):
    reasons=[]
    if not isinstance(theorem,str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*",theorem):
        raise ValueError("Invalid theorem identifier")
    for field in ("source_sha256","statement_sha256","image"):
        value=original.get(field)
        if not isinstance(value,str) or not value or value!=replay.get(field):
            reasons.append("mismatched_"+field)
    for label,record in (("original",original),("replay",replay)):
        evidence=record.get("compiler_evidence") or {}
        output=evidence.get("output")
        if record.get("exit_code")!=0 or evidence.get("exit_code")!=0:
            reasons.append(label+"_compile_failed")
        if evidence.get("output_truncated") is not False or not isinstance(output,str):
            reasons.append(label+"_incomplete_output")
        elif evidence.get("captured_output_sha256")!=hashlib.sha256(output.encode()).hexdigest():
            reasons.append(label+"_output_digest_mismatch")
        elif "sorryAx" in output or evidence.get("possible_unproven_assumptions")!=[]:
            reasons.append(label+"_possible_assumptions")
        elif "'"+theorem+"' does not depend on any axioms" not in output.splitlines():
            reasons.append(label+"_axiom_free_line_missing")
    return {"status":"blocked" if reasons else "matching_untrusted_axiom_evidence",
            "reasons":reasons,"operator_independence_verified":False,
            "formal_proof_verified":False,"prize_eligibility_verified":False,
            "championship_points":0}
