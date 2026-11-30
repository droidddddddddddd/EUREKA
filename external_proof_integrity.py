"""Validate external proof bytes without executing them or certifying mathematics."""
import hashlib
import re
from external_proof_index import inventory

MAX_BYTES = 2 * 1024 * 1024

def git_blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def inspect(path, data):
    snapshot, rows = inventory()
    if not isinstance(path, str) or path not in rows:
        raise ValueError("Unknown indexed proof")
    if not isinstance(data, bytes) or len(data) > MAX_BYTES:
        raise ValueError("Invalid proof bytes or size")
    row = rows[path]
    if len(data) != row["bytes"] or git_blob_sha(data) != row["git_blob"]:
        raise ValueError("Source fingerprint mismatch")
    source = data.decode("utf-8")
    return {
        "path": path,
        "revision": snapshot["revision"],
        "git_blob": row["git_blob"],
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "integrity_verified": True,
        "possible_unproven_assumptions": bool(re.search(r"\b(?:sorry|admit|axiom|unsafe)\b", source)),
        "formal_proof_verified": False,
        "statement_fidelity_verified": False,
        "prize_eligibility_verified": False,
        "origin": "external",
        "championship_points": 0,
    }
