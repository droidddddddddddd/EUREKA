"""Trusted workflow client: compile phase has no identity token; publish phase
never compiles or imports downloaded artifacts as code.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from automatic_ci_checker import source_for,canonical,sha,AUDIENCE
from tools.lean_pr_check import check

BASE="https://eureka-labs.onrender.com/api/proof-lab/automatic-checker/"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def request(url,headers=None,data=None):
    req=urllib.request.Request(url,headers=headers or {},data=data)
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=45) as r:
        raw=r.read(200001)
        if len(raw)>200000:raise ValueError("Oversized response")
        return json.loads(raw)

def compile_jobs(lean,out):
    if os.getenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN"):
        raise ValueError("Compiler job must not have OIDC permissions")
    await_release()
    batch=request(BASE+"jobs")
    jobs=batch["jobs"]
    if not isinstance(jobs,list) or len(jobs)>5:raise ValueError("Invalid bounded queue")
    version=subprocess.check_output([lean,"--version"],text=True,timeout=20).strip()
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        for entry in jobs:
            source=source_for(entry)
            path=Path(tmp)/"Check.lean"
            path.write_bytes(source.encode())
            receipt=check(str(path),lean,version,os.environ["GITHUB_SHA"],require_isolation=True)
            if receipt["network_isolated"] is not True or receipt["outcome"] not in ("passed","failed"):
                print("Retryable diagnostic",entry["artifact"],receipt["outcome"])
                continue
            receipt["file"]="Check.lean"
            results.append(dict(job=entry,revision=os.environ["GITHUB_SHA"],run_id=os.environ["GITHUB_RUN_ID"],
                run_attempt=os.environ["GITHUB_RUN_ATTEMPT"],receipt=receipt))
            print(entry["artifact"],receipt["outcome"])
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes(canonical(results))

def await_release():
    """Wait for the deployed intake to advertise support before requesting a token."""
    if os.environ.get("GITHUB_EVENT_NAME")!="push":return
    for attempt in range(10):
        try:
            state=request(BASE+"status")
            if "push" in state.get("supported_events",[]) and state.get("receipt_schema")==3:return
        except (OSError,ValueError):pass
        if attempt<9:time.sleep(10)
    raise ValueError("Deployed receipt intake has not enabled release-triggered receipts")

def publish(path):
    if path.stat().st_size>200000:raise ValueError("Oversized compiler batch")
    rows=json.loads(path.read_bytes())
    if not isinstance(rows,list) or len(rows)>5:raise ValueError("Invalid compiler batch")
    await_release()
    for row in rows:
        if any(row[k]!=os.environ[env] for k,env in (("revision","GITHUB_SHA"),("run_id","GITHUB_RUN_ID"),("run_attempt","GITHUB_RUN_ATTEMPT"))):
            raise ValueError("Mismatched run identity")
        source_for(row["job"])
        url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
        parsed=urllib.parse.urlsplit(url)
        if parsed.scheme!="https" or not parsed.hostname or not parsed.hostname.endswith(".actions.githubusercontent.com"):
            raise ValueError("Unexpected OIDC token issuer endpoint")
        audience=AUDIENCE+sha(canonical(row))
        token=request(url+("&" if parsed.query else "?")+urllib.parse.urlencode({"audience":audience}),
            {"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})["value"]
        result=request(BASE+"receipt",{"Authorization":"Bearer "+token,"Content-Type":"application/json"},canonical(row))
        print(row["job"]["artifact"],result["status"],result["outcome"])

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["compile","publish"])
    p.add_argument("--file",type=Path,required=True)
    p.add_argument("--lean")
    a=p.parse_args()
    if a.mode=="compile":compile_jobs(a.lean,a.file)
    else:publish(a.file)
