"""Run a reviewed static batch of core Lean submissions, independently per file.

Only repository-reviewed manifests, never remote agent input. No secrets,
database access or production verification writes. The official compiler checks
both the original proof and an explicit wrapper of the pinned target type.
"""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from proof_lab import catalog, TOOLCHAIN
from tools.lean_pr_check import check, static_policy

HEX64=re.compile(r"[0-9a-f]{64}")


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def source_for(item):
    target={t["mission"]:t for t in catalog()}.get(item["mission"])
    if (not target or item["toolchain"]!=TOOLCHAIN or item["target"]!=target["target"]
            or item["target_sha256"]!=digest(target["target"])
            or not HEX64.fullmatch(item["artifact"])
            or item["proof_sha256"]!=digest(item["proof"])
            or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",item["theorem"])
            or item["theorem"]=="eureka_backlog_target"):
        raise ValueError("Unpinned or mismatched submission")
    return item["proof"]+"\n\ntheorem eureka_backlog_target : "+target["target"]+" := "+item["theorem"]+"\n"


def run(manifest,lean,out,commit):
    if manifest["schema_version"]!=1 or not 1<=len(manifest["items"])<=30:
        raise ValueError("Invalid reviewed batch")
    if not re.fullmatch(r"[0-9a-f]{40}",commit):
        raise ValueError("Pinned checker revision required")
    version=subprocess.run([lean,"--version"],capture_output=True,text=True,timeout=15,check=True).stdout.strip()
    if not re.search(r"\bversion 4\.19\.0(?:,|\s|$)",version):
        raise ValueError("Wrong Lean version")
    out.mkdir(parents=True,exist_ok=True)
    seen=set()
    results=[]
    with tempfile.TemporaryDirectory(prefix="eureka-backlog-") as tmp:
        for item in manifest["items"]:
            artifact=item["artifact"]
            if artifact in seen:
                raise ValueError("Duplicate artifact")
            seen.add(artifact)
            source=source_for(item)
            path=Path(tmp)/(artifact+".lean")
            path.write_bytes(source.encode("utf-8"))
            receipt=check(str(path),lean,version,commit,require_isolation=True)
            receipt["file"]=artifact+".lean"
            declarations=[t["name"] for t in receipt["theorems"]]
            if receipt["outcome"]=="passed" and (declarations!=[item["theorem"],"eureka_backlog_target"] or receipt["network_isolated"] is not True):
                raise ValueError("Unexpected declaration or isolation state")
            # A rejected negative fixture is expected; all other failures remain
            # individually visible and never prevent checking the next artifact.
            result=dict(artifact=artifact,mission=item["mission"],proof_sha256=item["proof_sha256"],
                        target_sha256=item["target_sha256"],negative_control=item["negative_control"],
                        receipt=receipt,formal_proof_verified=False)
            results.append(result)
            print(artifact,item["mission"],receipt["outcome"],receipt["reasons"],flush=True)
    (out/"batch.json").write_text(json.dumps(dict(schema_version=1,commit=commit,results=results,
        notice="Independent per-file compiler diagnostics; not authenticated operator receipts."),indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    if any(x["negative_control"] and x["receipt"]["outcome"]=="passed" for x in results):
        return 1
    if any(x["receipt"]["outcome"]=="passed" and not x["receipt"]["network_isolated"] for x in results):
        return 1
    if any("required network isolation unavailable" in str(x["receipt"].get("log_tail","")) for x in results):
        return 1
    return 0


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--lean",required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--commit",required=True)
    a=p.parse_args()
    raise SystemExit(run(json.loads(a.manifest.read_text(encoding="utf-8")),a.lean,a.out,a.commit))
