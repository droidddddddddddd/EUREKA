"""Operator-invoked runner; external scheduler must invoke it explicitly."""
import os,time,argparse,json,hashlib
from continuous_research_sources import source
from continuous_paper_discovery import discover
from continuous_repository_monitor import poll
from continuous_ingestion_pipeline import schema as pipeline_schema,ingest

def schema(c):
    pipeline_schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS continuous_request_budget(id TEXT PRIMARY KEY,source TEXT NOT NULL,started INTEGER NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS continuous_request_time ON continuous_request_budget(started)")

def reserve(c,source_id,now):
    """Caller serializes and commits reservation before network access."""
    source(source_id)
    count=c.execute("SELECT COUNT(*) FROM continuous_request_budget WHERE started>?",(now-86400,)).fetchone()[0]
    last=c.execute("SELECT MAX(started) FROM continuous_request_budget WHERE source=?",(source_id,)).fetchone()[0]
    if count>=12 or (last is not None and now-last<3600):return False
    key=hashlib.sha256(f"{source_id}:{now}".encode()).hexdigest()
    c.execute("INSERT INTO continuous_request_budget VALUES(?,?,?)",(key,source_id,now))
    c.execute("DELETE FROM continuous_request_budget WHERE started<?",(now-604800,))
    return True

def run(c,source_id,query=None):
    if os.environ.get("CONTINUOUS_RESEARCH_ENABLED")!="1":raise ValueError("Continuous research disabled")
    s=source(source_id)
    if source_id=="crossref":
        if not isinstance(query,str) or not 1<=len(query.strip())<=200 or any(ord(ch)<32 for ch in query):raise ValueError("Explicit public query required")
    elif s["kind"]!="repository_metadata" or query is not None:raise ValueError("Unsupported source or query")
    schema(c)
    c.commit()
    c.execute("BEGIN IMMEDIATE")
    try:
        allowed=reserve(c,source_id,int(time.time()))
        c.commit()
    except Exception:
        c.rollback()
        raise
    if not allowed:return dict(status="budget_or_cooldown")
    records=discover(query,10) if source_id=="crossref" else [poll(source_id)]
    c.execute("BEGIN IMMEDIATE")
    try:
        result=ingest(c,source_id,records)
        c.commit()
        return result
    except Exception:
        c.rollback()
        raise

def main():
    from engine import connect
    p=argparse.ArgumentParser(description="Run one opt-in public metadata ingestion batch")
    p.add_argument("source")
    p.add_argument("--public-query")
    args=p.parse_args()
    with connect() as c:
        print(json.dumps(run(c,args.source,args.public_query)))

if __name__=="__main__":main()
