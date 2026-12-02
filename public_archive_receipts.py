"""Public evidence metadata only; never expose private logs or signatures."""
from publication_artifacts import download,schema
from proof_verification_profile import profile
from proof_audit import inspect
from formal_checker import job
import hashlib
from scientific_publications import public

def retrieve(c,publication,artifact):
    data=download(c,publication,artifact)
    if not data:return None
    result=dict(artifact=artifact,source_sha256=data["sha256"],toolchain=data["toolchain"],source_equivalence_verified=False,formal_proof_verified=False,novelty_verified=False,operator_independence_verified=False)
    try:
        original=job(c,artifact)
        proof_sha=hashlib.sha256(original["proof"].encode()).hexdigest()
        result.update(original_proof_sha256=proof_sha, released_source_matches_proof_text=data["sha256"]==proof_sha, checker_evidence_scope="original_pinned_artifact_only")
        p=profile(c,artifact)
        e=inspect(c,artifact)
        result.update(state=p["state"],replay_count=p["replay_count"],checker_outcome=p["checker_outcome"])
        if e["status"]=="ready_for_independent_replay":
            result.update({k:e["report"][k] for k in ("target_sha256","log_sha256","checker_revision")})
    except (ValueError,KeyError,TypeError,IndexError):
        result["state"]="invalid_evidence"
    return result

def listing(c,publication):
    schema(c)
    if not public(c,publication):return []
    return [r[0] for r in c.execute("SELECT artifact FROM publication_artifacts WHERE publication=? ORDER BY artifact LIMIT 50",(publication,)).fetchall()]
