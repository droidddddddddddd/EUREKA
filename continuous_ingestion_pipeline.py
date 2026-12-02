"""Trusted ingestion pipeline. Network retrieval occurs outside database transactions."""
import json,time,uuid
from continuous_research_revisions import observe
from continuous_research_notifications import schema as alert_schema,publish
from continuous_research_identity import identity,fingerprint
from continuous_research_sources import source

def schema(c):
    alert_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS continuous_ingestion_runs(id TEXT PRIMARY KEY,source TEXT NOT NULL,summary TEXT NOT NULL,created INTEGER NOT NULL)")

def ingest(c,source_id,records):
    """Caller owns transaction and serializes writes; rollback on any error."""
    source(source_id)
    if not isinstance(records,list) or len(records)>20:raise ValueError("Invalid batch size")
    for record in records:
        if not isinstance(record,dict) or record.get("source")!=source_id:raise ValueError("Source mismatch")
        identity(record)
        fingerprint(record)
        if len(json.dumps(record,ensure_ascii=True))>32000:raise ValueError("Metadata too large")
    schema(c)
    summary=dict(received=len(records),initial_observation=0,metadata_changed=0,unchanged=0,matched_missions=0,reassessment_signals=0)
    for record in records:
        result=observe(c,record)
        summary[result["status"]]+=1
        if result["status"]!="unchanged":
            summary["matched_missions"]+=publish(c,result["id"])
            summary["reassessment_signals"]+=int(result["reassessment_suggested"])
    run=uuid.uuid4().hex
    c.execute("INSERT INTO continuous_ingestion_runs VALUES(?,?,?,?)",(run,source_id,json.dumps(summary,sort_keys=True),int(time.time())))
    return dict(run=run,source=source_id,summary=summary,scientifically_verified=False)

def recent_runs(c,limit=20):
    if type(limit) is not int or not 1<=limit<=100:raise ValueError("Invalid limit")
    schema(c)
    return [dict(run=r[0],source=r[1],summary=json.loads(r[2]),created=r[3]) for r in c.execute("SELECT id,source,summary,created FROM continuous_ingestion_runs ORDER BY created DESC,id LIMIT ?",(limit,)).fetchall()]
