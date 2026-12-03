"""Mathlib container canary for reviewed partial mathematical artifacts only.

No live package queue, no production credentials or receipt publication.
Prepare the pinned upstream cache outside the sandbox, then mount it read-only.
"""
import argparse,hashlib,json,os,re,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.research_lean_container import container_args,run_bounded,IMAGE
from tools.check_mathlib_partials import validate,hadamard_correction,TOOLCHAIN,MATHLIB_REVISION
from tools.lean_pr_check import judge

LOCK_SHA="1009a101f52a9d5d8ca57666f0256bae91abdb693e0f27b5a4622cffcc38cf03"
MANIFEST=Path(__file__).resolve().parents[1]/"proofs/backlog/MathlibPartials20261202.json"
TIME_LIMIT=180

def sha(raw):return hashlib.sha256(raw).hexdigest()

def library_path(root,raw,toolchain=None):
    root=root.resolve(strict=True)
    if not raw.strip():raise ValueError("Empty library search path")
    core_lib=(toolchain.resolve(strict=True)/"lib/lean").resolve(strict=True) if toolchain is not None else None
    parts=[]
    for path in raw.strip().split(os.pathsep):
        p=Path(path)
        if not p.is_absolute():raise ValueError("Nonabsolute library path")
        # Lake includes search roots for packages without compiled modules.
        # Resolve existing ancestors and reject escapes even for absent roots.
        p=p.resolve(strict=False)
        if core_lib is not None and p==core_lib:
            parts.append("/lean/lib/lean")
            continue
        rel=p.relative_to(root)
        if p.exists() and not p.is_dir():raise ValueError("Invalid library path")
        if p.is_dir():parts.append("/mathlib/"+rel.as_posix())
    if not parts:raise ValueError("No existing library search directories")
    return ":".join(parts)

def args_for(root,lean_path,name,toolchain,source,command):
    args=container_args(name,toolchain,source,command)
    # Mathlib imports a considerably larger precompiled library.
    args[args.index("--memory=768m")]="--memory=3g"
    args[args.index("--memory-swap=768m")]="--memory-swap=3g"
    i=args.index("--entrypoint")
    args[i:i]=["--mount","type=bind,source="+str(root)+",target=/mathlib,readonly",
               "--env","LEAN_PATH="+lean_path]
    return args

def run(toolchain,root,raw_path,commit):
    if os.getenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN") or os.getenv("ACTIONS_ID_TOKEN_REQUEST_URL"):
        raise ValueError("No identity-bearing compiler jobs")
    if not re.fullmatch(r"[0-9a-f]{40}",commit):raise ValueError("Invalid revision")
    root=root.resolve(strict=True)
    toolchain=toolchain.resolve(strict=True)
    if sha((root/"lake-manifest.json").read_bytes())!=LOCK_SHA:raise ValueError("Dependency lock mismatch")
    lean_path=library_path(root,raw_path,toolchain)
    builder=lambda name,tc,src,cmd:args_for(root,lean_path,name,tc,src,cmd)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"Probe.lean";p.write_text("import Mathlib\n");p.chmod(0o444)
        state,rc,log=run_bounded(toolchain,p,["/bin/sh","-ec",
          "test \"$(id -u)\" = 65534; test ! -w /; test ! -w /mathlib; test ! -w /mathlib/lake-manifest.json; test -r /mathlib/.lake/build/lib/lean/Mathlib.olean; test ! -w /mathlib/.lake/build/lib/lean/Mathlib.olean; test ! -w /lean/bin/lean; test ! -w /proof.lean; test ! -e /var/run/docker.sock; test -z \"$(ls /sys/class/net | grep -v '^lo$' || true)\"; /lean/bin/lean --version"],
          args_builder=builder,time_limit=TIME_LIMIT)
        if state!="completed" or rc!=0 or not re.search(r"\bversion 4\.33\.1(?:,|\s|$)",log):raise RuntimeError("Isolation or toolchain probe failed: "+log[:1000])
    version=log.strip()
    manifest=json.loads(MANIFEST.read_text())
    if manifest["toolchain"]!=TOOLCHAIN or manifest["mathlib_revision"]!=MATHLIB_REVISION or len(manifest["items"])!=2:
        raise ValueError("Unexpected reviewed manifest")
    items=[*manifest["items"],hadamard_correction(manifest["items"][0])]
    results=[]
    for item,expected in zip(items,("failed","passed","passed")):
        src,names=validate(item)
        compiled=src.rstrip("\n")+"\n\n"+"".join("#print axioms "+n+"\n" for n in names)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"Check.lean";path.write_bytes(compiled.encode());path.chmod(0o444)
            state,rc,log=run_bounded(toolchain,path,["/lean/bin/lean","/proof.lean"],args_builder=builder,time_limit=TIME_LIMIT)
        if state!="completed" or rc is None or rc in (125,126,127,137,143):
            outcome="infrastructure_or_resource_limit";reasons=[state];axioms={}
        else:outcome,reasons,axioms=judge(rc,log,names,False)
        results.append(dict(artifact=item["artifact"],proof_sha256=item["proof_sha256"],compiled_source_sha256=sha(compiled.encode()),
            source_kind=item.get("source_kind","original_agent_artifact"),outcome=outcome,expected=expected,exit_code=rc,reasons=reasons,
            theorems=[dict(name=n,axioms=axioms.get(n)) for n in names],log=log,log_sha256=sha(log.encode()),formal_proof_verified=False,
            parent_problem_solved=False,novelty_verified=False))
        print(item["artifact"],item.get("source_kind","original_agent_artifact"),outcome,flush=True)
    return dict(toolchain=TOOLCHAIN,lean_version=version,mathlib_revision=MATHLIB_REVISION,dependency_lock_sha256=LOCK_SHA,
        image=IMAGE,revision=commit,isolation_probe_passed=True,scope="Reviewed partial proofs only; not parent conjecture certification.",results=results)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--toolchain",type=Path,required=True)
    p.add_argument("--mathlib",type=Path,required=True)
    p.add_argument("--lean-path",type=Path,required=True)
    p.add_argument("--commit",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    result=run(a.toolchain,a.mathlib,a.lean_path.read_text(),a.commit)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    raise SystemExit(0 if all(r["outcome"]==r["expected"] for r in result["results"]) else 1)
