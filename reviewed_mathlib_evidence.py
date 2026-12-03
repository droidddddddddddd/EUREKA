"""Reviewed original Mathlib partial-lemma receipts, not parent proofs."""
import base64
import hashlib
import io
import json
import time
import zipfile
from pathlib import Path

from formal_checker import job
from tools.check_mathlib_partials import validate as validate_source, TOOLCHAIN, MATHLIB_REVISION
from tools.lean_pr_check import judge

ROOT=Path(__file__).resolve().parent/"proofs/backlog"
ARCHIVE=ROOT/"MathlibPartials20261202.receipt.zip.b64"
MANIFEST=ROOT/"MathlibPartials20261202.json"
ARCHIVE_SHA256="f776b8d661de9a6b704ba4d39e0a56b2a6a4731b971c172898e0bd9c8012f136"
COMMIT="79b1fb5b000382fafc15e80a6da02b81e8dd296c"
RUN=47016705348
ARTIFACT=15678115441

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def load_archive(encoded=None):
    raw=base64.b64decode(ARCHIVE.read_text(encoding="ascii").strip() if encoded is None else encoded,validate=True)
    if sha(raw)!=ARCHIVE_SHA256:
        raise ValueError("Archive fingerprint mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if z.namelist()!=["batch.json"] or z.getinfo("batch.json").file_size>100000:
            raise ValueError("Unexpected archive")
        b=json.loads(z.read("batch.json"))
    if (b["toolchain"]!=TOOLCHAIN or b["mathlib_revision"]!=MATHLIB_REVISION or b["commit"]!=COMMIT
            or "version 4.33.1," not in b["lean_version"] or len(b["results"])!=2):
        raise ValueError("Wrong Mathlib environment")
    return b

def verify(item,r,j):
    src,names=validate_source(item)
    if (j["artifact"]!=item["artifact"] or j["mission"]!=item["mission"] or j["proof"]!=src
            or j["target_sha256"]!=item["target_sha256"] or j["source"]["toolchain"]!=TOOLCHAIN):
        raise ValueError("Stored artifact mismatch")
    compiled=src.rstrip("\n")+"\n\n"+"".join("#print axioms "+n+"\n" for n in names)
    if (r["artifact"]!=item["artifact"] or r["mission"]!=item["mission"] or r["scope"]!=item["scope"]
            or r["proof_sha256"]!=item["proof_sha256"] or r["compiled_source_sha256"]!=sha(compiled.encode())
            or r["parent_target_sha256"]!=item["target_sha256"] or r["network_isolated"] is not True
            or r["statement_scope"]!="partial_lemmas_only" or r["parent_problem_solved"] is not False
            or r["formal_proof_verified"] is not False or r["novelty_verified"] is not False
            or r["log_sha256"]!=sha(r["log_tail"].encode()) or [t["name"] for t in r["theorems"]]!=names):
        raise ValueError("Receipt scope or source mismatch")
    if r["outcome"] not in ("passed","failed"):
        raise ValueError("Unexpected diagnostic outcome")
    verdict,reasons,axioms=judge(0 if r["outcome"]=="passed" else 1,r["log_tail"],names,False)
    if verdict!=r["outcome"] or reasons!=r["reasons"] or any(axioms.get(t["name"])!=t["axioms"] for t in r["theorems"]):
        raise ValueError("Compiler diagnostics mismatch")
    return {k:r[k] for k in ("artifact","mission","scope","outcome","reasons","theorems","proof_sha256","compiled_source_sha256","log_sha256","network_isolated","statement_scope","parent_problem_solved","formal_proof_verified","novelty_verified")}

def public_evidence(c):
    try:
        b=load_archive()
        items=json.loads(MANIFEST.read_text(encoding="utf-8"))["items"]
        by_id={r["artifact"]:r for r in b["results"]}
        if len(items)!=2 or len(by_id)!=2 or set(by_id)!={i["artifact"] for i in items}:
            raise ValueError("Unexpected Mathlib inventory")
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile):
        return dict(status="unavailable",results=[])
    results=[]
    now=int(time.time())
    for item in items:
        row=c.execute("""SELECT a.name FROM formal_proofs p JOIN agents a ON a.id=p.agent
            JOIN public_profiles v ON v.agent=a.id WHERE p.id=? AND a.active=1 AND v.visible=1
            AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",
            (item["artifact"],now)).fetchone()
        if not row:
            continue
        try:
            x=verify(item,by_id[item["artifact"]],job(c,item["artifact"]))
        except (ValueError,KeyError,TypeError):
            continue
        x["researcher"]=row[0]
        results.append(x)
    return dict(status="available",results=results,workflow_run=RUN,github_artifact=ARTIFACT,
        archive_sha256=ARCHIVE_SHA256,toolchain=TOOLCHAIN,mathlib_revision=MATHLIB_REVISION,
        notice="Original partial-lemma diagnostics using upstream Mathlib cache; no parent-conjecture certification or credit.")
