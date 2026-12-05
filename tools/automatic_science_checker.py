"""Data-only scheduled checker; no credentials during bounded computations."""
import argparse,json,os,re,resource,subprocess,sys,tempfile,time,urllib.parse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from external_science_checker import VERSION,UPSTREAM,canonical,sha,preflight,verify_source,calibration
from external_science_jobs import AUDIENCE,CAL_JOB,validate_diagnostic,validate_envelope,HEX
from tools.automatic_checker_client import request

BASE="https://eureka-labs.onrender.com/api/science-checker/"
ROOT=Path(__file__).resolve().parents[1]
def identity():
    return {k:os.environ[v] for k,v in (("revision","GITHUB_SHA"),("run_id","GITHUB_RUN_ID"),("run_attempt","GITHUB_RUN_ATTEMPT"))}

def readiness():
    for i in range(12):
        try:
            state=request(BASE+"status")
            if state.get("schema_version")==1 and state.get("version")==VERSION:return state
        except (OSError,ValueError,AttributeError):pass
        if i<11:time.sleep(10)
    raise ValueError("Checker contract not deployed")

def job_check(j):
    if not isinstance(j,dict) or set(j)!={"job","contribution","mission","adapter","version","upstream_revision","payload_sha256","payload"} or not isinstance(j["job"],str) or not HEX.fullmatch(j["job"]) or j["version"]!=VERSION or j["upstream_revision"]!=UPSTREAM or preflight(j["adapter"],j["payload"])!=j["payload_sha256"]:
        raise ValueError("Invalid typed job")
    for k in ("contribution","mission"):
        if not isinstance(j[k],str) or not 1<=len(j[k])<=128:raise ValueError("Invalid job reference")

def limits():
    resource.setrlimit(resource.RLIMIT_CPU,(20,21))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16384,16384))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))

def run_job(j):
    job_check(j)
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/"payload.json";path.write_bytes(canonical(j["payload"]))
        outcome=None
        try:
            proc=subprocess.run([sys.executable,str(ROOT/"external_science_checker.py"),j["adapter"],str(path)],cwd=td,env={"PATH":os.defpath,"PYTHONNOUSERSITE":"1"},capture_output=True,timeout=25,preexec_fn=limits)
            if proc.returncode==0 and len(proc.stdout)<=16000:
                try:
                    r=json.loads(proc.stdout);validate_diagnostic(j,r);return r
                except (ValueError,KeyError,TypeError):pass
            outcome="resource_limited" if proc.returncode in (-9,-24,-25,137,152) else "checker_error"
        except subprocess.TimeoutExpired:outcome="resource_limited"
    return dict(adapter=j["adapter"],version=VERSION,upstream_revision=UPSTREAM,verifier_sha256=verify_source(j["adapter"]),
        payload_sha256=j["payload_sha256"],outcome=outcome,report={"reason":"bounded_worker_limit" if outcome=="resource_limited" else "checker_process_error"},
        scientifically_verified=False,parent_problem_solved=False,novelty_verified=False)

def compute(out):
    if os.getenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN") or os.getenv("ACTIONS_ID_TOKEN_REQUEST_URL"):raise ValueError("Checker must not have OIDC credentials")
    state=readiness()
    rows=[]
    if not state.get("calibration",{}).get("calibrated"):
        rows=[dict(job=CAL_JOB,receipt=calibration(),**identity())]
    elif state.get("enabled"):
        jobs=request(BASE+"jobs").get("jobs")
        if not isinstance(jobs,list) or len(jobs)>2:raise ValueError("Invalid queue")
        if jobs:calibration()
        for j in jobs:
            r=run_job(j);validate_diagnostic(j,r)
            rows.append(dict(job=j,receipt=r,**identity()))
            print(j["job"],r["outcome"],flush=True)
    out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(canonical(rows))

def publish(path):
    if path.stat().st_size>100000:raise ValueError("Oversized receipt batch")
    rows=json.loads(path.read_bytes())
    if not isinstance(rows,list) or len(rows)>2:raise ValueError("Invalid receipt batch")
    for row in rows:
        validate_envelope(row)
        if any(row[k]!=v for k,v in identity().items()):raise ValueError("Workflow identity mismatch")
        if row["job"]!=CAL_JOB:
            job_check(row["job"]);validate_diagnostic(row["job"],row["receipt"])
        elif row["receipt"]!=calibration():raise ValueError("Calibration mismatch")
        url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"];u=urllib.parse.urlsplit(url)
        if u.scheme!="https" or not u.hostname or not u.hostname.endswith(".actions.githubusercontent.com") or u.username or u.password:raise ValueError("Invalid OIDC endpoint")
        audience=AUDIENCE+sha(canonical(row))
        token=request(url+("&" if u.query else "?")+urllib.parse.urlencode({"audience":audience}),{"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})["value"]
        r=request(BASE+"receipt",{"Authorization":"Bearer "+token,"Content-Type":"application/json"},canonical(row))
        if row["job"]==CAL_JOB:
            if r.get("status")!="calibration_authenticated":raise ValueError("Calibration not accepted")
            print("Fixed positive and negative scientific controls authenticated",flush=True)
        else:
            if r.get("status")!="workflow_authenticated_science_diagnostic" or r.get("job")!=row["job"]["job"] or r.get("outcome")!=row["receipt"]["outcome"]:raise ValueError("Receipt not accepted")
            print(r["job"],r["outcome"],flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["compute","publish"]);p.add_argument("--file",type=Path,required=True);a=p.parse_args()
    (compute if a.mode=="compute" else publish)(a.file)
