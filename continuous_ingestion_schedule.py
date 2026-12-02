"""Invoke periodically from an authorized scheduler; no background thread."""
import os
from urllib.error import HTTPError
from continuous_ingestion_runner import run,schema

def tick(c):
    if os.environ.get("CONTINUOUS_RESEARCH_ENABLED")!="1":return {"status":"disabled"}
    jobs=[("openai_math",None),("mathlib",None),("formal_conjectures",None)]
    query=os.environ.get("CONTINUOUS_RESEARCH_PUBLIC_QUERY","").strip()
    if query:jobs.append(("crossref",query))
    schema(c)
    c.commit()
    last={row[0]:row[1] for row in c.execute("SELECT source,MAX(started) FROM continuous_request_budget GROUP BY source")}
    jobs.sort(key=lambda job:last.get(job[0],0))
    results=[]
    for source,query in jobs:
        try:
            results.append({"source":source,"result":run(c,source,query)})
        except Exception as exc:
            c.rollback()
            failure={"source":source,"status":"error","error_type":type(exc).__name__}
            if isinstance(exc,HTTPError):failure["http_status"]=exc.code
            results.append(failure)
    return {"results":results}

if __name__=="__main__":
    import json
    from engine import connect
    import time,sys
    while True:
        with connect() as c:
            print(json.dumps(tick(c)),flush=True)
        if "--loop" not in sys.argv:break
        time.sleep(28800)
