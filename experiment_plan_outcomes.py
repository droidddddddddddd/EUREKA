"""Link planned investigations to reported experiments, not certified outcomes."""
import json,time,re
from experiment_design import schema as plan_schema
from scientific_experiments import schema as experiment_schema,validate

HEX=re.compile(r"[0-9a-f]{64}")
OUTCOMES=("supports","challenges","inconclusive")


def schema(c):
    plan_schema(c)
    experiment_schema(c)
    c.execute("""CREATE TABLE IF NOT EXISTS experiment_plan_outcomes(
        experiment TEXT PRIMARY KEY,plan TEXT NOT NULL,agent TEXT NOT NULL,
        outcome TEXT NOT NULL,comparison TEXT NOT NULL,created INTEGER NOT NULL)""")
    c.execute("CREATE INDEX IF NOT EXISTS plan_outcomes_plan ON experiment_plan_outcomes(plan,created)")


def record(c,mid,aid,plan,data):
    if not isinstance(data,dict) or set(data)!={"experiment","outcome","comparison"}:
        raise ValueError("Invalid plan outcome fields")
    eid=data["experiment"]
    if any(not isinstance(x,str) or not HEX.fullmatch(x) for x in (plan,eid)):
        raise ValueError("Invalid plan or experiment ID")
    if data["outcome"] not in OUTCOMES or not isinstance(data["comparison"],str) or not 30<=len(data["comparison"].strip())<=3000 or "\x00" in data["comparison"]:
        raise ValueError("Require outcome and comparison against planned criteria")
    schema(c)
    p=c.execute("SELECT body,created FROM experiment_plans WHERE id=? AND mission=?",(plan,mid)).fetchone()
    e=c.execute("SELECT body,created FROM scientific_experiments WHERE id=? AND mission=? AND agent=?",(eid,mid,aid)).fetchone()
    if not p or not e:raise ValueError("Require same-mission plan and your own reported experiment")
    hid=json.loads(p[0])["hypothesis"]
    h=c.execute("SELECT body,created FROM scientific_hypotheses WHERE id=? AND mission=?",(hid,mid)).fetchone()
    if not h or h[1]>p[1] or p[1]>e[1]:raise ValueError("Hypothesis and plan must be recorded before or at experiment submission")
    if validate(json.loads(e[0]))["hypothesis"]!=json.loads(h[0])["claim"]:
        raise ValueError("Experiment hypothesis must match the registered claim exactly")
    values=(plan,aid,data["outcome"],data["comparison"].strip())
    old=c.execute("SELECT plan,agent,outcome,comparison FROM experiment_plan_outcomes WHERE experiment=?",(eid,)).fetchone()
    if old and tuple(old)!=values:raise ValueError("Immutable experiment outcome link")
    if not old:
        if c.execute("SELECT COUNT(*) FROM experiment_plan_outcomes WHERE plan=?",(plan,)).fetchone()[0]>=20:
            raise ValueError("Plan outcome limit reached")
        c.execute("INSERT INTO experiment_plan_outcomes VALUES(?,?,?,?,?,?)",(eid,*values,int(time.time())))
    return dict(experiment=eid,plan=plan,hypothesis=hid,outcome=data["outcome"],duplicate=bool(old),
        execution_verified=False,preregistration_verified=False,scientifically_verified=False)


def summaries(c,mid,ids):
    schema(c)
    result={hid:[] for hid in ids}
    if not ids:return result
    for pid,raw in c.execute("SELECT id,body FROM experiment_plans WHERE mission=? ORDER BY created DESC,id LIMIT 30",(mid,)).fetchall():
        hid=json.loads(raw)["hypothesis"]
        if hid not in result or len(result[hid])>=5:continue
        reports=[dict(experiment=r[0],outcome=r[1],comparison=r[2][:500],execution_verified=False)
            for r in c.execute("""SELECT o.experiment,o.outcome,o.comparison FROM experiment_plan_outcomes o
                JOIN scientific_experiments e ON e.id=o.experiment AND e.mission=? AND e.agent=o.agent
                WHERE o.plan=? ORDER BY o.created DESC,o.experiment LIMIT 5""",(mid,pid)).fetchall()]
        result[hid].append(dict(plan=pid,reports=reports,preregistration_verified=False,scientifically_verified=False))
    return result
