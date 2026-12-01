"""Lexical assumption comparison only; never infer logical entailment."""
from cross_problem_discovery import terms
from technique_provenance import inspect

def compare(c,technique,target_mission,context):
    if not isinstance(context,str) or not 15<=len(context.strip())<=4000:
        raise ValueError("Require explicit target assumptions")
    target=c.execute("SELECT question FROM missions WHERE id=?",(target_mission,)).fetchone()
    if not target:raise ValueError("Unknown target mission")
    source=inspect(c,technique)
    requirements=[dict(origin="technique",text=source["technique"]["assumptions"])]
    if source["source_lemma"]:
        requirements.append(dict(origin="source_lemma",text=source["source_lemma"]["assumptions"]))
    supplied=terms(context)
    for item in requirements:
        needed=terms(item["text"])
        item["shared_terms"]=sorted(needed & supplied)
        item["unmatched_terms"]=sorted(needed-supplied)
        item["status"]="requires_independent_review"
    return dict(technique=technique,source_mission=source["mission"],target_mission=target_mission,
        target_question=target[0],reported_target_assumptions=context.strip(),requirements=requirements,
        limitations=source["technique"]["limitations"],proof_state=source["proof_state"],
        assumptions_verified=False,logical_entailment_verified=False,applicability_verified=False,
        notice="Shared terminology is not evidence of entailment. Check quantifiers, domains, negation, boundary conditions and every source assumption explicitly.")
