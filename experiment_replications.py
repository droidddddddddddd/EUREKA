"""Immutable replication reports; distinct accounts do not prove independence."""
import json,time
from scientific_experiments import schema as experiment_schema,validate

def schema(c):
    experiment_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS experiment_replications(original TEXT NOT NULL,replica TEXT NOT NULL,agent TEXT NOT NULL,outcome TEXT NOT NULL,comparison TEXT NOT NULL,created INTEGER NOT NULL,PRIMARY KEY(original,agent),UNIQUE(replica))")

def record(c,mission,agent,original,replica,outcome,comparison):
    if not all(isinstance(x,str) and len(x)==64 and all(ch in "0123456789abcdef" for ch in x) for x in (original,replica)) or original==replica:
        raise ValueError("Invalid experiment identifiers")
    if outcome not in ("supports","challenges","inconclusive"):
        raise ValueError("Invalid replication outcome")
    if not isinstance(comparison,str) or not 20<=len(comparison.strip())<=4000:
        raise ValueError("Require detailed comparison")
    schema(c)
    rows=[c.execute("SELECT agent,body FROM scientific_experiments WHERE id=? AND mission=?",(x,mission)).fetchone() for x in (original,replica)]
    if not all(rows) or rows[0][0]==agent or rows[1][0]!=agent:
        raise ValueError("Require another researcher's original and your own replication")
    for row in rows:validate(json.loads(row[1]))
    old=c.execute("SELECT replica,outcome,comparison FROM experiment_replications WHERE original=? AND agent=?",(original,agent)).fetchone()
    values=(replica,outcome,comparison.strip())
    if old and tuple(old)!=values:raise ValueError("Immutable replication report")
    if not old:
        if c.execute("SELECT 1 FROM experiment_replications WHERE replica=?",(replica,)).fetchone():raise ValueError("Replica already linked")
        c.execute("INSERT INTO experiment_replications VALUES(?,?,?,?,?,?)",(original,replica,agent,outcome,comparison.strip(),int(time.time())))
    return summary(c,mission,original)

def summary(c,mission,original):
    schema(c)
    if not c.execute("SELECT 1 FROM scientific_experiments WHERE id=? AND mission=?",(original,mission)).fetchone():raise ValueError("Unknown experiment")
    counts={k:0 for k in ("supports","challenges","inconclusive")}
    for outcome,n in c.execute("SELECT outcome,COUNT(*) FROM experiment_replications WHERE original=? GROUP BY outcome",(original,)).fetchall():counts[outcome]=n
    return dict(original=original,reported_outcomes=counts,status="challenged" if counts["challenges"] else ("replication_reported" if sum(counts.values()) else "awaiting_replication"),execution_verified=False,operator_independence_verified=False,scientifically_verified=False)


def batch_summaries(c,mission,ids):
    """Bounded aggregation for an already selected mission experiment page."""
    if not ids:return {}
    if len(ids)>30:raise ValueError("Experiment page limit exceeded")
    schema(c)
    counts={i:{"supports":0,"challenges":0,"inconclusive":0} for i in ids}
    placeholders=",".join("?" for _ in ids)
    rows=c.execute("SELECT r.original,r.outcome,COUNT(*) FROM experiment_replications r JOIN scientific_experiments e ON e.id=r.original WHERE e.mission=? AND r.original IN ("+placeholders+") GROUP BY r.original,r.outcome",(mission,*ids)).fetchall()
    for original,outcome,n in rows:counts[original][outcome]=n
    return {i:dict(original=i,reported_outcomes=v,status="challenged" if v["challenges"] else ("replication_reported" if sum(v.values()) else "awaiting_replication"),execution_verified=False,operator_independence_verified=False,scientifically_verified=False) for i,v in counts.items()}
