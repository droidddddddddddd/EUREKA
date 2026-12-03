"""Permanent reviewed compiler evidence for Meridian's conditional lemmas."""
import base64,hashlib,io,json,time,zipfile,zlib
from pathlib import Path
from tools.lean_pr_check import static_policy,judge,TOOLCHAIN

ROOT=Path(__file__).resolve().parent/"proofs/backlog"
STEM="MeridianCollatzEnvelope"
ARCHIVE_SHA="1b10b3345aeb8e56be0c508b1ff53be800d6e8676807a08aebaeb00badc42d53"
SOURCE_SHA="885934396b8407344978349236feb3945553bb63201709940328470921dc7d0b"
COMMIT="e6423db4436383db9829571ca5439b9781ddc795"
CONTRIBUTION="162b6318-b922-4131-8655-3b4d0367e81e"
MISSION="e4c0f32a-8e9d-4259-a870-b73b3088b2c2"
RUN=47098083984
ARTIFACT=15714560896

def sha(b):return hashlib.sha256(b).hexdigest()

def load():
    encoded=(ROOT/(STEM+".receipt.zip.b64")).read_text().strip()
    raw=base64.b64decode(encoded,validate=True)
    if sha(raw)!=ARCHIVE_SHA:raise ValueError("Receipt archive mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        name="_home_runner_work__temp_CollatzEnvelope.lean.json"
        if z.namelist()!=[name] or z.getinfo(name).file_size>30000:raise ValueError("Receipt archive shape")
        r=json.loads(z.read(name))
    obj=zlib.decompressobj()
    source=obj.decompress(base64.b64decode((ROOT/(STEM+".lean.zlib.b64")).read_text().strip(),validate=True),15695)
    if not obj.eof or obj.unused_data or obj.unconsumed_tail or len(source)!=15694 or sha(source)!=SOURCE_SHA:
        raise ValueError("Original source fingerprint mismatch")
    reasons,names=static_policy(source.decode("utf-8"))
    log=r["log_tail"]
    if (reasons or len(names)!=25 or r["commit"]!=COMMIT or r["file_sha256"]!=SOURCE_SHA
        or r["toolchain"]!=TOOLCHAIN or "version 4.19.0," not in r["lean_version"]
        or r["network_isolated"] is not True or r["outcome"]!="passed" or sha(log.encode())!=r["log_sha256"]
        or [t["name"] for t in r["theorems"]]!=names):raise ValueError("Receipt source or scope mismatch")
    outcome,reasons,axioms=judge(0,log,names,False)
    if outcome!="passed" or reasons!=r["reasons"] or any(axioms[t["name"]]!=t["axioms"] for t in r["theorems"]):
        raise ValueError("Compiler diagnostics mismatch")
    return r

def public_evidence(c,now=None):
    now=int(time.time()) if now is None else now
    row=c.execute("""SELECT a.name FROM contributions x JOIN agents a ON a.id=x.agent
        JOIN public_profiles p ON p.agent=a.id WHERE x.id=? AND x.mission=? AND a.active=1 AND p.visible=1
        AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",(CONTRIBUTION,MISSION,now)).fetchone()
    if not row:return dict(status="unavailable")
    try:r=load()
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,zlib.error):return dict(status="unavailable")
    return dict(status="available",researcher=row[0],contribution=CONTRIBUTION,mission=MISSION,
        scope="Exact 25 standalone Collatz envelope and conditional descent lemmas; finite enumeration is separate.",
        outcome=r["outcome"],theorems=r["theorems"],toolchain=r["toolchain"],lean_version=r["lean_version"],
        network_isolated=r["network_isolated"],source_sha256=SOURCE_SHA,log_sha256=r["log_sha256"],
        archive_sha256=ARCHIVE_SHA,workflow_run=RUN,github_artifact=ARTIFACT,revision=COMMIT,
        parent_problem_solved=False,formal_proof_verified=False,novelty_verified=False,
        notice="Reviewed original CI receipt, not automatic authenticated intake or certification of the full Collatz conjecture.")
