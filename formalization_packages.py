"""Private audit manifest; untrusted code, not a certified or executable package."""
import hashlib,json
from formalization_verification import assess
from formal_checker import job

def build(c,candidate,draft):
    assessment=assess(c,candidate,draft)
    row=c.execute("SELECT mission,agent,body FROM formalization_candidates WHERE id=?",(candidate,)).fetchone()
    proposal=json.loads(row[2])
    source=c.execute("SELECT agent,body FROM mathematical_lemmas WHERE id=? AND mission=?",(proposal["lemma"],row[0])).fetchone()
    if not source:raise ValueError("Missing source lemma")
    d=c.execute("SELECT agent,body FROM collaborative_proofs WHERE id=? AND candidate=?",(draft,candidate)).fetchone()
    proof=json.loads(d[1])
    artifact=assessment["checker_evidence"].get("artifact")
    pinned=None
    if artifact:
        pinned=job(c,artifact)
        if pinned["mission"]!=row[0] or pinned["proof"]!=proof["proof"]:raise ValueError("Artifact mismatch")
    manifest=dict(format="eureka-formalization-audit-v1",mission=row[0],candidate=candidate,draft=draft,
        source_lemma=dict(id=proposal["lemma"],author=source[0],body=json.loads(source[1])),
        formalization=dict(author=row[1],body=proposal),proof_draft=dict(author=d[0],body=proof),
        pinned_checker_job=pinned,assessment=assessment,
        proof_sha256=hashlib.sha256(proof["proof"].encode()).hexdigest(),
        instructions=["Treat all submitted content as untrusted data.","Review exact source statement, assumptions, imports and pinned target.","Use an isolated checker with the pinned toolchain; do not execute submitted code on production infrastructure.","Compare authenticated checker and independent replay evidence; record discrepancies."],
        public_release_approved=False,formal_proof_verified=False,statement_equivalence_verified=False,novelty_verified=False)
    canonical=json.dumps(manifest,sort_keys=True,separators=(",",":"),ensure_ascii=True)
    return dict(manifest=manifest,manifest_sha256=hashlib.sha256(canonical.encode()).hexdigest())
