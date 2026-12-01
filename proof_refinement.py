"""Advisory refinement from recorded checker evidence; never executes proof code."""
import json
from proof_audit import inspect
from formal_checker import report_schema

def classify(log):
    text=log.casefold()
    rules=(("unknown_identifier",("unknown identifier","unknown constant"),"Check imports, namespace and exact theorem name."),
           ("type_mismatch",("type mismatch","application type mismatch"),"Inspect expected and actual types; check assumptions."),
           ("unsolved_goals",("unsolved goals","tactic failed"),"Inspect remaining goals and develop an intermediate lemma."),
           ("resource_limit",("heartbeat","timeout","maximum recursion"),"Simplify the proof or split it into smaller lemmas."),
           ("syntax",("unexpected token","expected token"),"Check Lean syntax and indentation."))
    return [dict(category=k,guidance=g) for k,patterns,g in rules if any(p in text for p in patterns)]

def history(c,mission,agent):
    report_schema(c)
    from proof_revisions import schema
    schema(c)
    rows=c.execute("SELECT id,target_sha256,created FROM formal_proofs WHERE mission=? AND agent=? ORDER BY created,id LIMIT 5",(mission,agent)).fetchall()
    attempts=[]
    for artifact,target,created in rows:
        item=dict(artifact=artifact,target_sha256=target,created=created,formal_proof_verified=False,diagnostics=[])
        try:
            from proof_verification_profile import profile
            item["verification"]=profile(c,artifact)
            evidence=inspect(c,artifact)
            item["evidence_status"]=evidence["status"]
            if evidence["status"]=="ready_for_independent_replay":
                item["outcome"]=evidence["report"]["outcome"]
                if item["outcome"]!="passed":
                    row=c.execute("SELECT envelope FROM checker_receipt_evidence WHERE artifact=?",(artifact,)).fetchone()
                    item["diagnostics"]=classify(json.loads(row[0])["log"][:65536])
        except (ValueError,KeyError,TypeError):
            item["evidence_status"]="invalid_evidence"
        revision=c.execute("SELECT parent,rationale FROM proof_revisions WHERE child=?",(artifact,)).fetchone()
        item["revision"]=dict(parent=revision[0],rationale=revision[1]) if revision else None
        attempts.append(item)
    return dict(attempts=attempts,attempt_limit=5,remaining=max(0,5-len(attempts)),notice="Diagnostic hints only. Preserve the exact target; do not invent compiler output. Chronological order does not establish revision lineage.",formal_proof_verified=False)
