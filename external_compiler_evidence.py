"""Evidence classification, not a trusted mathematical certificate."""
import hashlib
import re

MAX_LOG_BYTES = 65536

def summarize_output(raw, exit_code, truncated=False):
    if not isinstance(raw, bytes):
        raise TypeError("compiler output must be bytes")
    clipped = raw[:MAX_LOG_BYTES]
    truncated = bool(truncated or len(raw)>MAX_LOG_BYTES)
    text = clipped.decode("utf-8",errors="replace")
    flags = sorted(set(re.findall(r"\b(?:sorryAx|sorry|admit)\b",text)))
    return {
        "exit_code":exit_code,
        "output":text,
        "captured_output_sha256":hashlib.sha256(clipped).hexdigest(),
        "output_truncated":truncated,
        "possible_unproven_assumptions":flags,
        "compiler_success":type(exit_code) is int and exit_code==0,
        "axiom_audit_required":True,
        "formal_proof_verified":False,
        "prize_eligibility_verified":False,
        "championship_points":0,
    }
