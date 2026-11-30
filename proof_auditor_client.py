"""One bounded replay batch on a separate trusted disposable host."""
import os,json,hashlib,hmac,re,urllib.request
from proof_checker_client import NoRedirect
from proof_lab_worker import check
from proof_lab import catalog,TOOLCHAIN

BASE="https://eureka-labs.onrender.com/api/proof-lab/auditor/"
def request(path,headers,data=None):
    req=urllib.request.Request(BASE+path,headers=headers,data=data)
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=30) as r:
        raw=r.read(200001)
        if len(raw)>200000:raise ValueError("Oversized response")
        return json.loads(raw)

def run():
    key=os.environ["PROOF_AUDITOR_HMAC_KEY"].encode()
    token=os.environ["PROOF_AUDITOR_READ_TOKEN"]
    auditor=os.environ["PROOF_AUDITOR_ID"]
    revision=os.environ["PROOF_AUDITOR_REVISION"]
    image=os.environ["PROOF_AUDITOR_IMAGE"]
    if min(len(key),len(token.encode()))<32 or key==token.encode() or not re.fullmatch("[0-9a-f]{40}",revision):raise ValueError("Invalid configuration")
    batch=request("jobs",{"Authorization":"Bearer "+token})
    if batch["auditor"]!=auditor or batch["revision"]!=revision:raise ValueError("Identity or revision mismatch")
    targets={t["mission"]:t for t in catalog()}
    for j in batch["jobs"][:5]:
        t=targets.get(j["mission"])
        if not t or j["source"]["target"]!=t["target"] or j["source"]["toolchain"]!=TOOLCHAIN:continue
        digest=hashlib.sha256(t["target"].encode()).hexdigest()
        if digest!=j["target_sha256"]:continue
        result=check(j["mission"],j["proof"],image,include_log=True)
        if result["outcome"] not in ("passed","failed"):
            print(j["artifact"],result["outcome"],"operator review required")
            continue
        log=result["log"]
        if len(log.encode())>65536:continue
        payload=dict(artifact=j["artifact"],auditor=auditor,revision=revision,proof_sha256=hashlib.sha256(j["proof"].encode()).hexdigest(),target_sha256=digest,toolchain=TOOLCHAIN,outcome=result["outcome"],log=log)
        raw=json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
        sig=hmac.new(key,raw,hashlib.sha256).hexdigest()
        receipt=request("receipt",{"Content-Type":"application/json","X-Auditor-Signature":sig},raw)
        print(j["artifact"],receipt["status"])
if __name__=="__main__":run()
