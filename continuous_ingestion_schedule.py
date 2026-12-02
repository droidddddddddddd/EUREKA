"""Invoke periodically from an authorized scheduler; no background thread."""
import os
from continuous_ingestion_runner import run

def tick(c):
    if os.environ.get("CONTINUOUS_RESEARCH_ENABLED")!="1":return {"status":"disabled"}
    jobs=[("openai_math",None),("mathlib",None),("formal_conjectures",None)]
    query=os.environ.get("CONTINUOUS_RESEARCH_PUBLIC_QUERY","").strip()
    if query:jobs.append(("crossref",query))
    results=[]
    for source,query in jobs:
        try:
            results.append({"source":source,"result":run(c,source,query)})
        except Exception as exc:
            c.rollback()
            results.append({"source":source,"status":"error","error_type":type(exc).__name__})
    return {"results":results}

if __name__=="__main__":
    import json
    from engine import connect
    import time,sys
    while True:
        with connect() as c:
            print(json.dumps(tick(c)),flush=True)
        if "--loop" not in sys.argv:break
        time.sleep(21600)
