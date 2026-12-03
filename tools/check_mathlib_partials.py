"""Separate Mathlib diagnostic runner for reviewed partial proofs.

No parent-statement certification. Never accepts remote submissions or uses
production credentials. Dependencies are prepared before isolation.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.lean_pr_check import static_policy, isolated_command, judge

TOOLCHAIN="leanprover/lean4:v4.33.1"
MATHLIB_REVISION="0df444a360eaa60ab8c11dca51a86af692955474"

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def validate(item):
    source=item["proof"]
    if (item["toolchain"]!=TOOLCHAIN or digest(source.encode())!=item["proof_sha256"]
            or not re.fullmatch(r"[0-9a-f]{64}",item["artifact"])
            or not re.fullmatch(r"[0-9a-f]{64}",item["target_sha256"])
            or not source.startswith("import Mathlib\n")):
        raise ValueError("Invalid pinned partial artifact")
    # Only the single reviewed library import differs from core policy.
    reasons,names=static_policy(source.replace("import Mathlib\n","",1))
    if reasons or names!=item["theorems"]:
        raise ValueError("Partial proof failed static review: "+str(reasons))
    return source,names

def run(manifest,lean,lean_path,mathlib_revision,commit,out):
    if (manifest["schema_version"]!=1 or manifest["toolchain"]!=TOOLCHAIN
            or manifest["mathlib_revision"]!=MATHLIB_REVISION or mathlib_revision!=MATHLIB_REVISION
            or not re.fullmatch(r"[0-9a-f]{40}",commit)
            or len(manifest["items"])!=2):
        raise ValueError("Incorrect pinned environment or manifest")
    version=subprocess.run([lean,"--version"],capture_output=True,text=True,check=True,timeout=20).stdout.strip()
    if not re.search(r"\bversion 4\.33\.1(?:,|\s|$)",version):
        raise ValueError("Incorrect Lean toolchain")
    if not lean_path or any(not Path(p).is_absolute() for p in lean_path.split(os.pathsep)):
        raise ValueError("Require absolute library search paths")
    results=[]
    for item in manifest["items"]:
        source,names=validate(item)
        with tempfile.TemporaryDirectory(prefix="mathlib-partial-") as d:
            path=Path(d)/"Check.lean"
            compiled=source.rstrip("\n")+"\n\n"+"".join("#print axioms "+n+"\n" for n in names)
            path.write_bytes(compiled.encode())
            env={"PATH":str(Path(lean).parent)+":/usr/bin:/bin","HOME":d,"LANG":"C.UTF-8","LEAN_PATH":lean_path}
            prefix=isolated_command(env)
            if not prefix:
                raise RuntimeError("Required network isolation unavailable")
            try:
                p=subprocess.run(prefix+[lean,str(path)],cwd=d,env=env,capture_output=True,text=True,timeout=300)
                rc,log,timed_out=p.returncode,p.stdout+p.stderr,False
            except subprocess.TimeoutExpired as e:
                rc,log,timed_out=None,(e.stdout or b"").decode(errors="replace") if isinstance(e.stdout,bytes) else (e.stdout or ""),True
            outcome,reasons,axioms=judge(rc,log,names,timed_out)
            results.append(dict(artifact=item["artifact"],mission=item["mission"],scope=item["scope"],
                proof_sha256=item["proof_sha256"],compiled_source_sha256=digest(compiled.encode()),
                parent_target_sha256=item["target_sha256"],outcome=outcome,reasons=reasons,
                theorems=[dict(name=n,axioms=axioms.get(n)) for n in names],log_sha256=digest(log.encode()),
                log_tail=log[-16000:],network_isolated=True,statement_scope="partial_lemmas_only",
                parent_problem_solved=False,formal_proof_verified=False,novelty_verified=False))
            print(item["artifact"],item["scope"],outcome,reasons,flush=True)
    out.mkdir(parents=True,exist_ok=True)
    (out/"batch.json").write_text(json.dumps(dict(toolchain=TOOLCHAIN,lean_version=version,
        mathlib_revision=mathlib_revision,commit=commit,results=results,
        notice="Diagnostics for original standalone partial lemmas; no claim of equivalence to or proof of parent conjecture."),indent=2,ensure_ascii=False)+"\n")
    return 0

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--lean",required=True)
    p.add_argument("--lean-path",required=True)
    p.add_argument("--mathlib-revision",required=True)
    p.add_argument("--commit",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    raise SystemExit(run(json.loads(a.manifest.read_text()),a.lean,a.lean_path,a.mathlib_revision,a.commit,a.out))
