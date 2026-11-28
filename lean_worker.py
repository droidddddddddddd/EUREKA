"""Standalone experimental checker. Run only on a dedicated disposable host.
No database access. Output is an audit candidate, never a verification certificate.
The operator supplies a locally installed, audited image pinned by digest.
"""
import argparse, hashlib, json, pathlib, re, subprocess, tempfile

# Initial smoke-test target only; external catalogue targets need a trusted harness.
TARGET="∀ n : Nat, n = n"
def check(proof,image):
    if not re.fullmatch(r"[a-zA-Z0-9./:_-]+@sha256:[0-9a-f]{64}",image):
        raise ValueError("Require digest-pinned image")
    if not isinstance(proof,str) or not 1<=len(proof)<=16000:
        raise ValueError("Invalid proof")
    # Narrow initial grammar: no arbitrary Lean commands, imports, or tactics.
    if proof.strip() not in ("by intro n; rfl","fun n => rfl","by intro n; exact rfl"):
        return {"outcome":"unsupported","formal_proof_verified":False}
    source="theorem eureka_fixture : "+TARGET+" := "+proof.strip()+"\n#print axioms eureka_fixture\n"
    with tempfile.TemporaryDirectory() as directory:
        p=pathlib.Path(directory)/"Fixture.lean"
        p.write_text(source,encoding="utf-8")
        p.chmod(0o444)
        pathlib.Path(directory).chmod(0o755)
        cmd=["docker","run","--rm","--pull=never","--network=none","--read-only",
             "--cap-drop=ALL","--security-opt=no-new-privileges","--pids-limit=64",
             "--memory=512m","--cpus=1","--user=65534:65534",
             "--tmpfs","/tmp:rw,noexec,nosuid,size=32m","--mount",
             "type=bind,source="+str(p)+",target=/Fixture.lean,readonly",
             "--entrypoint","lean",image,"/Fixture.lean"]
        try:
            result=subprocess.run(cmd,capture_output=True,timeout=30,check=False)
        except (OSError,subprocess.TimeoutExpired):
            return {"outcome":"error_or_timeout","formal_proof_verified":False}
        log=result.stdout+result.stderr
        passed=result.returncode==0 and b"does not depend on any axioms" in result.stdout
        return {"outcome":"fixture_passed" if passed else "failed","log_sha256":hashlib.sha256(log).hexdigest(),"image":image,"formal_proof_verified":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--image",required=True)
    p.add_argument("--proof",default="by intro n; rfl")
    a=p.parse_args()
    print(json.dumps(check(a.proof,a.image),indent=2))
