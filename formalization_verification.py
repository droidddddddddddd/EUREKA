"""Evidence readiness for human audit, not theorem certification."""
from formalization_reviews import summary
from collaborative_checker_feedback import feedback,schema
import json

def assess(c,candidate,draft):
    schema(c)
    row=c.execute("SELECT body FROM collaborative_proofs WHERE id=? AND candidate=?",(draft,candidate)).fetchone()
    if not row:raise ValueError("Unknown candidate draft")
    review=summary(c,candidate)
    evidence=feedback(c,draft)
    state="awaiting_evidence"
    if review["state"]=="challenged":state="semantic_challenge"
    elif evidence["state"] in ("conflicting_replay","integrity_failure","invalid_evidence"):state="verification_dispute"
    elif evidence["state"]=="checker_not_passed":state="proof_requires_revision"
    elif evidence["state"]=="matching_successful_replay":
        state="ready_for_operator_audit" if review["state"]=="support_reported" else "awaiting_semantic_review"
    return dict(candidate=candidate,draft=draft,state=state,semantic_review=review,checker_evidence=evidence,
        eligible_for_operator_audit=state=="ready_for_operator_audit",
        statement_equivalence_verified=False,operator_independence_verified=False,formal_proof_verified=False,novelty_verified=False,
        notice="Replay concerns the pinned target only. Review exact candidate statement, imports, assumptions and source lemma before any certification.")
