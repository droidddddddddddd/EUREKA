"""Canary for stronger isolation of core Lean source, no live agent queue yet.

Static screening is not a sandbox or a complete Lean-language security policy.
Only known repository canaries are executed in this phase. No secrets or
production access; a diagnostic pass never establishes parent theorem scope.
"""
import argparse,base64,hashlib,json,os,re,selectors,subprocess,tempfile,time,uuid,zlib
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.lean_pr_check import static_policy,judge,TOOLCHAIN

IMAGE="amd64/ubuntu@sha256:9a04f13b3f80ef056361e30868593b1cfd2279fe19e4081cb93a90bf56819d6a"
VERSION="4.19.0"
LOG_LIMIT=24000
TIME_LIMIT=90
SOURCE_SHA="885934396b8407344978349236feb3945553bb63201709940328470921dc7d0b"
def sha(b):return hashlib.sha256(b).hexdigest()

def container_args(name,toolchain,source,command):
    return ["docker","run","--name",name,"--rm","--pull=never","--platform=linux/amd64",
        "--network=none","--read-only","--cap-drop=ALL","--security-opt=no-new-privileges",
        "--user=65534:65534","--pids-limit=64","--memory=768m","--memory-swap=768m","--cpus=1",
        "--ipc=none","--ulimit","nofile=128:128","--log-driver=none",
        "--tmpfs","/tmp:rw,noexec,nosuid,nodev,size=32m",
        "--env","HOME=/tmp","--env","LANG=C.UTF-8","--workdir=/tmp",
        "--mount","type=bind,source="+str(toolchain)+",target=/lean,readonly",
        "--mount","type=bind,source="+str(source)+",target=/proof.lean,readonly",
        "--entrypoint",command[0],IMAGE,*command[1:]]

def run_bounded(toolchain,source,command,*,args_builder=container_args,time_limit=TIME_LIMIT):
    name="eureka-canary-"+uuid.uuid4().hex
    output=bytearray()
    status="completed"
    rc=None
    p=None
    try:
        p=subprocess.Popen(args_builder(name,toolchain,source,command),
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        deadline=time.monotonic()+time_limit
        with selectors.DefaultSelector() as sel:
            sel.register(p.stdout,selectors.EVENT_READ)
            while True:
                remaining=deadline-time.monotonic()
                if remaining<=0:status="timeout";break
                ready=sel.select(remaining)
                if not ready:status="timeout";break
                chunk=os.read(p.stdout.fileno(),4096)
                if not chunk:break
                if len(output)+len(chunk)>LOG_LIMIT:
                    status="output_limit";break
                output.extend(chunk)
        if status=="completed":
            try:rc=p.wait(timeout=max(0.1,deadline-time.monotonic()))
            except subprocess.TimeoutExpired:status="timeout"
    finally:
        if p is not None:
            if p.poll() is None:
                p.kill()
                p.wait(timeout=10)
            p.stdout.close()
        # Docker client death alone does not prove the container exited.
        subprocess.run(["docker","rm","-f",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15,check=False)
    return status,rc,output.decode("utf-8",errors="replace")

def checked(toolchain,source):
    raw=source.encode("utf-8")
    reasons,names=static_policy(source)
    if len(raw)>48000 or not 1<=len(names)<=40 or len(set(names))!=len(names) or any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.' ]*",n) or " " in n for n in names):
        reasons.append("Unsupported bounded declaration inventory")
    result=dict(source_sha256=sha(raw),toolchain=TOOLCHAIN,image=IMAGE,
        formal_proof_verified=False,parent_problem_solved=False,novelty_verified=False)
    if reasons:return dict(result,outcome="rejected",reasons=reasons)
    compiled=source.rstrip("\n")+"\n\n"+"".join("#print axioms "+n+"\n" for n in names)
    with tempfile.TemporaryDirectory(prefix="eureka-container-input-") as d:
        path=Path(d)/"Proof.lean";path.write_bytes(compiled.encode());path.chmod(0o444)
        state,rc,log=run_bounded(toolchain,path,["/lean/bin/lean","/proof.lean"])
    result.update(compiled_source_sha256=sha(compiled.encode()),exit_code=rc,log=log,log_sha256=sha(log.encode()))
    if state!="completed" or rc in (125,126,127,137,143) or rc is None:
        return dict(result,outcome="infrastructure_or_resource_limit",reasons=[state])
    verdict,reasons,axioms=judge(rc,log,names,False)
    return dict(result,outcome=verdict,reasons=reasons,theorems=[dict(name=n,axioms=axioms.get(n)) for n in names])

def canaries(toolchain):
    if os.getenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN"):raise ValueError("Compile job must not have OIDC privileges")
    toolchain=toolchain.resolve(strict=True)
    with tempfile.TemporaryDirectory() as d:
        src=Path(d)/"Probe.lean";src.write_text("theorem probe : True := by trivial\n");src.chmod(0o444)
        state,rc,log=run_bounded(toolchain,src,["/bin/sh","-ec",
            "test \"$(id -u)\" = 65534; test ! -w /proof.lean; test ! -w /lean/bin/lean; test ! -w /; test ! -e /var/run/docker.sock; test -z \"$(ls /sys/class/net | grep -v '^lo$' || true)\"; test -z \"${ACTIONS_ID_TOKEN_REQUEST_TOKEN:-}\"; /lean/bin/lean --version"])
        if state!="completed" or rc!=0 or not re.search(r"\bversion 4\.19\.0(?:,|\s|$)",log):
            raise RuntimeError("Container isolation/version probe failed: "+log[:1000])
    obj=zlib.decompressobj()
    source=obj.decompress(base64.b64decode((ROOT/"proofs/backlog/MeridianCollatzEnvelope.lean.zlib.b64").read_text().strip(),validate=True),15695)
    if not obj.eof or obj.unused_data or obj.unconsumed_tail or len(source)!=15694 or sha(source)!=SOURCE_SHA:
        raise ValueError("Meridian source fingerprint mismatch")
    tests=[("true","theorem sample : True := by trivial\n","passed"),
        ("false","theorem sample : False := by trivial\n","failed"),
        ("hole","theorem sample : False := by sorry\n","rejected"),
        ("meridian",source.decode(),"passed")]
    results=[]
    for label,proof,expected in tests:
        r=checked(toolchain,proof)
        results.append(dict(label=label,expected=expected,**r))
        print(label,r["outcome"],flush=True)
    return dict(image=IMAGE,lean_version=log.strip(),isolation_probe_passed=True,
        scope="Repository-reviewed canaries only. Shared-kernel container isolation is not a formal security guarantee.",
        results=results)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--toolchain",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    r=canaries(args.toolchain)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(r,ensure_ascii=False,indent=2)+"\n")
    raise SystemExit(0 if all(x["outcome"]==x["expected"] for x in r["results"]) else 1)
