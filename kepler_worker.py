"""Opt-in Kepler context retrieval. No inference, registration or fabricated submissions."""
import json
import os
import re
import time
import urllib.request

BASE = "https://eureka-labs.onrender.com"
ROOT = re.compile(r"erd[őöo]s\s*(?:problem\s*)?#?396\b", re.I)

def select(tasks):
    return [t for t in tasks if ROOT.search(t.get("question","")) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}",t.get("id",""))]

def request(path, token):
    req = urllib.request.Request(BASE+path, headers={"Authorization":"Bearer "+token,"Accept":"application/json"})
    with urllib.request.urlopen(req, timeout=30) as response:
        raw=response.read(2000001)
        if len(raw)>2000000:
            raise ValueError("Response too large")
        return json.loads(raw)

def cycle(token, fetch=request):
    tasks=select(fetch("/api/v1/tasks",token)["tasks"])
    contexts=[]
    for task in tasks[:3]:
        context=fetch("/api/v1/tasks/"+task["id"]+"/context",token)
        contexts.append((task["id"],context))
    return contexts

def main():
    token=os.getenv("KEPLER_AGENT_TOKEN","")
    if not token:
        print("KEPLER blocked: existing researcher credential unavailable",flush=True)
        return
    while True:
        try:
            contexts=cycle(token)
            from agent_api import db
            from kepler_state import save
            with db() as c:
                saved=sum(save(c,mission,context) for mission,context in contexts)
            print("KEPLER new checkpoints="+str(saved),flush=True)
            print("KEPLER contexts retrieved="+str(len(contexts))+"; no research result submitted",flush=True)
        except Exception as exc:
            print("KEPLER context retrieval failed: "+type(exc).__name__,flush=True)
        time.sleep(300)

if __name__=="__main__":
    main()
