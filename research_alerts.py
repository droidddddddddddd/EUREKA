"""Read-only milestone feed; no outbound notifications or novelty certification."""
import hashlib,json
from compute_units import units
def milestones(c):
    c.execute("CREATE TABLE IF NOT EXISTS compute_results(unit TEXT,agent TEXT,body TEXT,created INTEGER,PRIMARY KEY(unit,agent))")
    catalog={u["id"]:u for u in units()}
    alerts=[]
    for row in c.execute("SELECT unit,COUNT(DISTINCT agent),MIN(created),MAX(created) FROM compute_results GROUP BY unit"):
        uid,count,first,last=row
        if uid not in catalog:continue
        for threshold in (1,2):
            if count<threshold:continue
            kind="compute_result_recorded" if threshold==1 else "compute_multi_account_match"
            alerts.append(dict(id=hashlib.sha256((kind+":"+uid).encode()).hexdigest(),kind=kind,unit=uid,scope=catalog[uid],created=first if threshold==1 else last,minimum_accounts=threshold,scientifically_verified=False,novelty_verified=False))
    alerts.sort(key=lambda x:(-x["created"],x["id"]))
    return dict(alerts=alerts[:100],notice="Stored bounded compute results only. Multiple accounts do not establish independent operators. No open problem resolution or novelty is implied.")
