"""Conservative evidence profile; no new execution or certification."""
from proof_audit import inspect
from independent_proof_audit import status

def profile(c,artifact):
    original=inspect(c,artifact)
    replay=status(c,artifact)
    outcome=original.get("report",{}).get("outcome")
    state="awaiting_evidence"
    if original["status"]=="integrity_failure":
        state="integrity_failure"
    elif original["status"]=="ready_for_independent_replay":
        if replay["status"]=="disputed":
            state="conflicting_replay"
        elif outcome!="passed":
            state="checker_not_passed"
        elif replay["status"]=="matching_authenticated_replay":
            state="matching_successful_replay"
        else:
            state="awaiting_independent_replay"
    return dict(artifact=artifact,state=state,checker_outcome=outcome,
        replay_count=replay["replay_count"],integrity_checks=original.get("checks",{}),
        eligible_for_further_audit=state=="matching_successful_replay",
        operator_independence_verified=False,formal_proof_verified=False,novelty_verified=False)
