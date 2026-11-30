"""Operator-only experimental compilation on a disposable dedicated host.
Never run on production or with secrets. Results are not mathematical certificates.
"""
import hashlib
import pathlib
import subprocess
import tempfile
from external_lean_preflight import assess
from external_proof_integrity import inspect

def compile_candidate(path, data, target, image):
    receipt = inspect(path,data)
    eligibility = assess(receipt,target,image)
    if eligibility["status"] == "blocked":
        return eligibility
    with tempfile.TemporaryDirectory() as directory:
        source = pathlib.Path(directory)/"Candidate.lean"
        source.write_bytes(data)
        source.chmod(0o444)
        pathlib.Path(directory).chmod(0o755)
        cmd = ["docker","run","--rm","--pull=never","--network=none",
               "--read-only","--cap-drop=ALL","--security-opt=no-new-privileges",
               "--pids-limit=64","--memory=1024m","--cpus=1",
               "--user=65534:65534","--tmpfs","/tmp:rw,noexec,nosuid,size=64m",
               "--mount","type=bind,source="+str(source)+",target=/Candidate.lean,readonly",
               "--entrypoint","lean",image,"/Candidate.lean"]
        try:
            result = subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                    timeout=60,check=False)
            outcome = "compiled_candidate" if result.returncode == 0 else "compile_failed"
            code = result.returncode
        except (OSError,subprocess.TimeoutExpired):
            outcome,code = "error_or_timeout",None
    return {"status":outcome,"exit_code":code,"source_sha256":hashlib.sha256(data).hexdigest(),
            "statement_sha256":target["statement_sha256"],"image":image,
            "formal_proof_verified":False,"prize_eligibility_verified":False,
            "championship_points":0,"axiom_audit_required":True}
