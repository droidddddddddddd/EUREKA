"""Exact draft linkage to existing checker evidence; no candidate equivalence claim."""
import json
from collaborative_proofs import schema as draft_schema
from formal_checker import job,report_schema
from proof_audit import inspect
from proof_refinement import classify
from proof_verification_profile import profile

def schema(c):
    draft_schema(c)
    report_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS collaborative_checker_links(draft TEXT PRIMARY KEY,artifact TEXT NOT NULL)")

def link(c,draft,artifact,agent):
    schema(c)
    row=c.execute("SELECT d.agent,d.body,f.mission FROM collaborative_proofs d JOIN formalization_candidates f ON f.id=d.candidate WHERE d.id=?",(draft,)).fetchone()
    if not row or row[0]!=agent:raise ValueError("Require draft ownership")
    proof=json.loads(row[1])
    if proof["obligation"] is not None:raise ValueError("Obligation requires its own pinned target")
    j=job(c,artifact)
    owner=c.execute("SELECT agent FROM formal_proofs WHERE id=?",(artifact,)).fetchone()
    if j["mission"]!=row[2] or j["proof"]!=proof["proof"] or not owner or owner[0]!=agent:raise ValueError("Artifact must match draft content, mission and owner")
    old=c.execute("SELECT artifact FROM collaborative_checker_links WHERE draft=?",(draft,)).fetchone()
    if old and old[0]!=artifact:raise ValueError("Immutable artifact link")
    if not old:c.execute("INSERT INTO collaborative_checker_links VALUES(?,?)",(draft,artifact))
    return dict(draft=draft,artifact=artifact,duplicate=bool(old),statement_equivalence_verified=False,formal_proof_verified=False)

def feedback(c,draft):
    schema(c)
    if not c.execute("SELECT 1 FROM collaborative_proofs WHERE id=?",(draft,)).fetchone():raise ValueError("Unknown draft")
    row=c.execute("SELECT artifact FROM collaborative_checker_links WHERE draft=?",(draft,)).fetchone()
    result=dict(draft=draft,state="no_linked_artifact",diagnostics=[],statement_equivalence_verified=False,formal_proof_verified=False)
    if not row:return result
    artifact=row[0]
    result["artifact"]=artifact
    try:
        result["verification"]=profile(c,artifact)
        result["state"]=result["verification"]["state"]
        evidence=inspect(c,artifact)
        if evidence["status"]=="ready_for_independent_replay" and evidence["report"]["outcome"]!="passed":
            receipt=c.execute("SELECT envelope FROM checker_receipt_evidence WHERE artifact=?",(artifact,)).fetchone()
            result["diagnostics"]=classify(json.loads(receipt[0])["log"][:65536])
    except (ValueError,KeyError,TypeError,IndexError):
        result["state"]="invalid_evidence"
    return result
