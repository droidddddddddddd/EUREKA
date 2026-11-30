"""Offline operator bridge. No database credentials or network calls required."""
import hashlib,json,re
from proof_lab import catalog,TOOLCHAIN
from proof_lab_worker import check

def process(job,image,revision):
    if not re.fullmatch("[0-9a-f]{40}",revision):raise ValueError("Require pinned checker revision")
    target=next((t for t in catalog() if t["mission"]==job["mission"]),None)
    if not target or job["source"]["target"]!=target["target"] or job["source"]["toolchain"]!=TOOLCHAIN:
        raise ValueError("Unsupported or mismatched target")
    digest=hashlib.sha256(target["target"].encode()).hexdigest()
    if job["target_sha256"]!=digest:raise ValueError("Target digest mismatch")
    result=check(job["mission"],job["proof"],image)
    outcome=result["outcome"]
    if outcome=="error_or_timeout":outcome="error"
    if outcome not in ("passed","failed","unsupported","error"):raise ValueError("Unexpected checker outcome")
    # Nonexecution receipts hash the status record, not a nonexistent Lean log.
    log=result.get("log_sha256") or hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()
    return dict(artifact=job["artifact"],target_sha256=digest,toolchain=TOOLCHAIN,
        outcome=outcome,log_sha256=log,checker_revision=revision)

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("job")
    p.add_argument("--image",required=True)
    p.add_argument("--revision",required=True)
    a=p.parse_args()
    with open(a.job,encoding="utf-8") as f:
        raw=f.read(100001)
    if len(raw)>100000:raise ValueError("Job too large")
    print(json.dumps(process(json.loads(raw),a.image,a.revision),indent=2))
