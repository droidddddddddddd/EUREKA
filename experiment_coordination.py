"""Advisory coordination, not execution or exclusive assignment."""
import json,time
from experiment_plans import schema as plan_schema
from scientific_experiments import schema as experiment_schema

def schema(c):
    plan_schema(c)
    experiment_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS experiment_plan_results(plan TEXT NOT NULL,experiment TEXT PRIMARY KEY,agent TEXT NOT NULL,comparison TEXT NOT NULL,created INTEGER NOT NULL)")

def link(c,mission,agent,plan,experiment,comparison):
    if not isinstance(comparison,str) or not 20<=len(comparison.strip())<=4000:raise ValueError("Require prediction comparison")
    schema(c)
    p=c.execute("SELECT agent,created FROM experiment_plans WHERE id=? AND mission=?",(plan,mission)).fetchone()
    e=c.execute("SELECT agent,created FROM scientific_experiments WHERE id=? AND mission=?",(experiment,mission)).fetchone()
    if not p or not e or e[0]!=agent:raise ValueError("Require existing plan and owned experiment in same mission")
    if e[1]<p[1]:raise ValueError("Experiment record predates plan")
    old=c.execute("SELECT plan,agent,comparison FROM experiment_plan_results WHERE experiment=?",(experiment,)).fetchone()
    values=(plan,agent,comparison.strip())
    if old and tuple(old)!=values:raise ValueError("Immutable result link")
    if not old:c.execute("INSERT INTO experiment_plan_results VALUES(?,?,?,?,?)",(plan,experiment,agent,comparison.strip(),int(time.time())))
    return dict(plan=plan,experiment=experiment,duplicate=bool(old),execution_verified=False,preregistration_verified=False,scientifically_verified=False)

def opportunities(c,mission):
    schema(c)
    rows=c.execute("""SELECT p.id,p.hypothesis,p.agent,p.body,COUNT(r.experiment)
        FROM experiment_plans p LEFT JOIN experiment_plan_results r ON r.plan=p.id
        WHERE p.mission=? GROUP BY p.id,p.hypothesis,p.agent,p.body,p.created
        ORDER BY COUNT(r.experiment),p.created,p.id LIMIT 30""",(mission,)).fetchall()
    return dict(plans=[dict(id=r[0],hypothesis=r[1],agent=r[2],plan=json.loads(r[3]),reported_results=r[4],suggestion="investigate_or_coordinate" if not r[4] else "replicate_or_challenge") for r in rows],advisory_only=True,notice="No reported result does not imply no active work. Coordinate with researchers; independent replication is encouraged.")
