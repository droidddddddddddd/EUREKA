"""Strict diagnostic receipt for the pinned pilot; never a certification."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent/"external/lefttosolve"

def pilot_receipt():
    execution=json.loads((ROOT/"verification-pilot-execution.json").read_text())
    verdict=json.loads((ROOT/"verification-pilot-verdict.json").read_text())
    pilot=json.loads((ROOT/"verification-pilot.json").read_text())
    if execution["status"]!="upstream_checker_replay_accepted_artifact_hash_matched" or execution["artifact"].get("integrity_checked") is not True:
        raise ValueError("Unconfirmed diagnostic provenance")
    if verdict.get("ok") is not True or verdict.get("verdict")!="accepted" or verdict.get("errors")!=[]:
        raise ValueError("Diagnostic not accepted")
    if verdict.get("theorem")!="OMA.solution" or verdict.get("target")!=execution["diagnostic"]["target"] or verdict.get("file")!=execution["diagnostic"]["file"]:
        raise ValueError("Diagnostic target mismatch")
    if execution["proof"]["git_blob"]!="24a05875bbe8be75019ee388a9bcc1f2e8b29229":
        raise ValueError("Unexpected proof identity")
    body=dict(schema_version=1,kind="external_diagnostic",execution=execution,verdict=verdict,pinned_pilot=pilot,formal_proof_verified=False,operator_independence_verified=False,parent_problem_solved=False,championship_points=0)
    digest=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()).hexdigest()
    return dict(body=body,receipt_sha256=digest,authenticated=False)
