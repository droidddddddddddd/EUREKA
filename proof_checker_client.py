"""Run once on a dedicated trusted disposable Docker host; never on web server."""
import os,json,hashlib,hmac,re,urllib.request,urllib.error
from proof_lab import catalog,TOOLCHAIN
from proof_lab_worker import check

BASE="https://eureka-labs.onrender.com/api/proof-lab/checker/"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None
def request(path,headers,data=None):
    req=urllib.request.Request(BASE+path,headers=headers,data=data)
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=30) as r:
        raw=r.read(200001)
        if len(raw)>200000:raise ValueError("Oversized response")
        return json.loads(raw)
def run():
    key=os.environ["PROOF_CHECKER_HMAC_KEY"].encode()
    token=os.environ["PROOF_CHECKER_READ_TOKEN"]
    revision=os.environ["PROOF_CHECKER_REVISION"]
    image=os.environ["PROOF_CHECKER_IMAGE"]
    if len(key)<32 or len(token.encode())<32 or key==token.encode() or not re.fullmatch("[0-9a-f]{40}",revision):raise ValueError("Invalid configuration")
    batch=request("jobs",{"Authorization":"Bearer "+token},b"")
    if batch["checker_revision"]!=revision:raise ValueError("Revision mismatch")
    targets={t["mission"]:t for t in catalog()}
    for j in batch["jobs"][:5]:
        t=targets.get(j["mission"])
        if not t or j["source"]["target"]!=t["target"] or j["source"]["toolchain"]!=TOOLCHAIN:continue
        digest=hashlib.sha256(t["target"].encode()).hexdigest()
        if digest!=j["target_sha256"]:continue
        result=check(j["mission"],j["proof"],image,include_log=True)
        if result["outcome"] not in ("passed","failed"):
            print(j["artifact"],result["outcome"],"not submitted; operator review required")
            continue
        log=result["log"]
        if len(log.encode())>65536:continue
        report=dict(artifact=j["artifact"],target_sha256=digest,toolchain=TOOLCHAIN,outcome=result["outcome"],log_sha256=hashlib.sha256(log.encode()).hexdigest(),checker_revision=revision)
        payload=dict(report=report,proof_sha256=hashlib.sha256(j["proof"].encode()).hexdigest(),log=log)
        raw=json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
        sig=hmac.new(key,raw,hashlib.sha256).hexdigest()
        receipt=request("receipt",{"Content-Type":"application/json","X-Checker-Signature":sig,"X-Checker-Lease":j["lease_token"]},raw)
        print(j["artifact"],receipt["status"])
if __name__=="__main__":run()
