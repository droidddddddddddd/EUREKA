"""Reported evidence prioritizes investigation, never automatically adjudicates claims."""
from experiment_coordination import schema as coordination_schema
from experiment_replications import schema as replication_schema
from hypothesis_challenges import schema as challenge_schema

def overview(c,mission,hypothesis):
    coordination_schema(c)
    replication_schema(c)
    challenge_schema(c)
    if not c.execute("SELECT 1 FROM scientific_hypotheses WHERE id=? AND mission=?",(hypothesis,mission)).fetchone():
        raise ValueError("Unknown hypothesis")
    plans=c.execute("SELECT COUNT(*) FROM experiment_plans WHERE mission=? AND hypothesis=?",(mission,hypothesis)).fetchone()[0]
    results=c.execute("""SELECT COUNT(*) FROM experiment_plan_results r JOIN experiment_plans p ON p.id=r.plan WHERE p.mission=? AND p.hypothesis=?""",(mission,hypothesis)).fetchone()[0]
    challenges=c.execute("SELECT COUNT(*) FROM hypothesis_challenges WHERE hypothesis=?",(hypothesis,)).fetchone()[0]
    outcomes={k:0 for k in ("supports","challenges","inconclusive")}
    for outcome,n in c.execute("""SELECT x.outcome,COUNT(*) FROM experiment_replications x JOIN experiment_plan_results r ON r.experiment=x.original JOIN experiment_plans p ON p.id=r.plan WHERE p.mission=? AND p.hypothesis=? GROUP BY x.outcome""",(mission,hypothesis)).fetchall():
        outcomes[outcome]=n
    action="design_experiment"
    if challenges or outcomes["challenges"]:action="investigate_conflicting_evidence"
    elif results:action="replicate_or_challenge"
    elif plans:action="coordinate_experiment"
    return dict(hypothesis=hypothesis,plans=plans,reported_results=results,reported_counterexamples=challenges,reported_replications=outcomes,recommended_action=action,scientifically_verified=False,refutation_verified=False,notice="Counts describe reported evidence, not independent verification or scientific confidence.")
