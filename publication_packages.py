"""Authenticated research drafts only; no automatic publication or certification."""
import json,hashlib
from discovery_candidates import schema
from hypothesis_challenges import retrieve as challenges
from hypothesis_novelty import retrieve as novelty
from candidate_replication import retrieve as replications
def package(c,mid,cid):
    schema(c)
    row=c.execute("SELECT body,created FROM discovery_candidates WHERE id=? AND mission=?",(cid,mid)).fetchone()
    if not row:raise ValueError("Unknown candidate")
    candidate=json.loads(row[0])
    hid=candidate["hypothesis"]
    h=c.execute("SELECT body FROM scientific_hypotheses WHERE id=? AND mission=?",(hid,mid)).fetchone()
    e=c.execute("SELECT body FROM contributions WHERE id=? AND mission=?",(candidate["contribution"],mid)).fetchone()
    if not h or not e:raise ValueError("Missing source evidence")
    plan=None
    if candidate["experiment"]:
        p=c.execute("SELECT body FROM experiment_plans WHERE id=? AND mission=?",(candidate["experiment"],mid)).fetchone()
        if not p:raise ValueError("Missing experiment plan")
        plan=json.loads(p[0])
    from hypothesis_refinement import lineage,assessments
    from experiment_plan_outcomes import summaries
    from shared_proof_memory import snapshot
    import time
    challenge_records=challenges(c,mid,hid)
    for item in challenge_records:
        item["independent_assessments"]=assessments(c,mid,item["id"])
    planned_outcomes=summaries(c,mid,[hid])[hid]
    proof_evidence=snapshot(c,mid,int(time.time()),contribution=candidate["contribution"])
    from answer_assembly import inspect
    assembly=inspect(c,mid,candidate.get("assembly"),int(time.time()))
    from candidate_lean_links import listing as linked_proofs
    candidate_proofs=linked_proofs(c,mid,cid,int(time.time())) if assembly else []
    result=dict(version=2,candidate_lean_links=candidate_proofs,answer_assembly=assembly,mission=mid,candidate_id=cid,created=row[1],candidate=candidate,
        hypothesis_refinement=lineage(c,hid),planned_experiment_outcomes=planned_outcomes,
        contribution_proof_evidence=proof_evidence,
        hypothesis=json.loads(h[0]),experiment=plan,contribution=json.loads(e[0]),
        challenges=challenge_records,novelty=novelty(c,mid,hid),
        replications=replications(c,mid,cid),
        status="unpublished_unverified_draft",scientifically_verified=False,publication_eligible=False,
        notice="Untrusted source records; challenge and novelty reports concern the hypothesis, not necessarily the exact finding. No certification.")
    result["sha256"]=hashlib.sha256(json.dumps(result,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return result
