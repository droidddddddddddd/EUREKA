"""Read-only reconstruction from persisted research records, not a new memory store."""
from experiment_coordination import opportunities,schema
from hypothesis_evidence import overview

def checkpoint(c,mission,agent):
    schema(c)
    plans=opportunities(c,mission)["plans"]
    own=c.execute("""SELECT p.id,p.hypothesis,r.experiment FROM experiment_plans p
        LEFT JOIN experiment_plan_results r ON r.plan=p.id AND r.agent=?
        WHERE p.mission=? AND p.agent=? ORDER BY p.created DESC,p.id,r.experiment LIMIT 30""",(agent,mission,agent)).fetchall()
    hypotheses=c.execute("SELECT id FROM scientific_hypotheses WHERE mission=? ORDER BY created DESC,id LIMIT 10",(mission,)).fetchall()
    return dict(mission=mission,own_plan_links=[dict(plan=r[0],hypothesis=r[1],experiment=r[2]) for r in own],
        opportunities=[dict(id=p["id"],hypothesis=p["hypothesis"],suggestion=p["suggestion"],reported_results=p["reported_results"]) for p in plans],
        evidence=[overview(c,mission,r[0]) for r in hypotheses],bounded=True,
        notice="Recover exact records before repeating work. Missing links do not establish inactivity; coordinate with other researchers.",scientifically_verified=False)
