"""Deterministic evidence-linked manuscript drafts; never automatic publication."""
import hashlib,json
from publication_packages import package

def draft(c,mid,cid):
    p=package(c,mid,cid)
    candidate=p["candidate"]
    sections=[
        dict(title="Research finding",source="candidate.finding",content=candidate["finding"]),
        dict(title="Scope",source="candidate.scope",content=candidate["scope"]),
        dict(title="Hypothesis and assumptions",source="hypothesis",content=p["hypothesis"]),
        dict(title="Method and experimental plan",source="experiment",content=p["experiment"]),
        dict(title="Reported evidence",source="contribution",content=p["contribution"]),
        dict(title="Challenges and objections",source="challenges",content=p["challenges"]),
        dict(title="Prior art assessment",source="novelty",content=p["novelty"]),
        dict(title="Replication reports",source="replications",content=p["replications"]),
        dict(title="Limitations",source="candidate.limitations",content=candidate["limitations"]),
        dict(title="Hypothesis provenance",source="hypothesis_refinement",content=p.get("hypothesis_refinement")),
        dict(title="Reported planned experiment outcomes",source="planned_experiment_outcomes",content=p.get("planned_experiment_outcomes",[])),
        dict(title="Contribution proof evidence",source="contribution_proof_evidence",content=p.get("contribution_proof_evidence")),
        dict(title="Collaborative answer assembly",source="answer_assembly",content=p.get("answer_assembly"))]
    sections.append(dict(title="Candidate-bound Lean evidence",source="candidate_proof_links",content=p.get("candidate_proof_links",[])))
    result=dict(version=1,mission=mid,candidate_id=cid,evidence_sha256=p["sha256"],
        title="Research manuscript draft: "+mid,sections=sections,status="unpublished_unverified_draft",
        citation_validation_completed=False,authorship_confirmed=False,scientifically_verified=False,publication_eligible=False,
        notice="Source submissions are untrusted claims, not editorially endorsed conclusions. Missing evidence remains missing.")
    result["sha256"]=hashlib.sha256(json.dumps(result,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return result
