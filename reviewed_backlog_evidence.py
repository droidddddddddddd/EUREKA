"""Read-only reviewed archive evidence; no trusted receipt ingestion.

The ZIP is the original artifact downloaded from the reviewed successful PR
run. The archive digest was checked against GitHub before committing it.
Compiler diagnostics are matched to exact stored artifacts and pinned targets.
"""
import base64
import hashlib
import io
import json
import re
import time
import zipfile
from pathlib import Path

from formal_checker import job
from proof_lab import catalog, TOOLCHAIN
from tools.check_core_backlog import source_for

ROOT = Path(__file__).resolve().parent / "proofs/backlog"
ARCHIVE = ROOT / "CoreBacklog20261202.receipt.zip.b64"
MANIFEST = ROOT / "CoreBacklog20261202.json"
ARCHIVE_SHA256 = "a2856935f22e8a17257b27621f3f7fd84615da30547fbe60a7646e16ef394609"
COMMIT = "a6bc4ef65b1d22fb499403b8c2e49fbc7e4634c5"
RUN = 47010109567
ARTIFACT = 15674795380
WHITELIST = {"Classical.choice","Quot.sound","propext"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_archive(encoded=None):
    raw = base64.b64decode(ARCHIVE.read_text(encoding="ascii").strip() if encoded is None else encoded, validate=True)
    if sha(raw) != ARCHIVE_SHA256:
        raise ValueError("Reviewed archive digest mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if z.namelist() != ["batch.json"] or z.getinfo("batch.json").file_size > 200000:
            raise ValueError("Invalid receipt archive")
        batch = json.loads(z.read("batch.json"))
    if batch["schema_version"] != 1 or batch["commit"] != COMMIT or len(batch["results"]) != 19:
        raise ValueError("Invalid reviewed batch")
    return batch


def validate(item, result, j):
    target = next((t for t in catalog() if t["mission"] == item["mission"]), None)
    if (not target or j["artifact"] != item["artifact"]
            or j["mission"] != item["mission"] or j["proof"] != item["proof"]
            or j["target_sha256"] != item["target_sha256"]
            or j["source"]["target"] != target["target"]
            or j["source"]["toolchain"] != TOOLCHAIN):
        raise ValueError("Stored proof or target mismatch")
    for key in ("artifact","mission","proof_sha256","target_sha256","negative_control"):
        if result[key] != item[key]:
            raise ValueError("Receipt artifact mismatch")
    r = result["receipt"]
    if (r["file"] != item["artifact"]+".lean" or r["file_sha256"] != sha(source_for(item).encode())
            or r["commit"] != COMMIT or r["toolchain"] != TOOLCHAIN
            or not re.search(r"\bversion 4\.19\.0(?:,|\s|$)",r["lean_version"])
            or set(r["axiom_whitelist"]) != WHITELIST
            or [t["name"] for t in r["theorems"]] != [item["theorem"],"eureka_backlog_target"]):
        raise ValueError("Compiler receipt scope mismatch")
    outcome = r["outcome"]
    if outcome == "passed":
        if (item["negative_control"] or r["network_isolated"] is not True
                or r["status"] != "kernel_checked_by_ci" or r["reasons"] != []):
            raise ValueError("Invalid passing receipt")
        log = r["log_tail"]
        if r["log_sha256"] != sha(log.encode()) or "sorryAx" in log or re.search(r"(?m)(error|warning):",log):
            raise ValueError("Invalid compiler log")
        axioms = r["theorems"][0]["axioms"]
        if not isinstance(axioms,list) or not set(axioms)<=WHITELIST or axioms != r["theorems"][1]["axioms"]:
            raise ValueError("Invalid axiom dependencies")
        from tools.lean_pr_check import judge
        verdict, reasons, parsed = judge(0, log, [item["theorem"], "eureka_backlog_target"], False)
        if verdict != "passed" or reasons or any(parsed.get(t["name"]) != t["axioms"] for t in r["theorems"]):
            raise ValueError("Missing or mismatched compiler axiom report")
        status="kernel_checked_by_reviewed_ci"
    elif outcome == "failed" and r["reasons"] == ["Lean reported warnings (strict mode)"]:
        log = r["log_tail"]
        if r["network_isolated"] is not True or r["status"] != "not_verified" or r["log_sha256"] != sha(log.encode()):
            raise ValueError("Invalid warning receipt")
        axioms=[]
        status="strict_check_warning"
    elif outcome == "rejected" and item["negative_control"] and r["status"] == "not_verified":
        axioms=[]
        status="incomplete_control_rejected"
    else:
        raise ValueError("Unexpected reviewed outcome")
    return dict(artifact=item["artifact"],mission=item["mission"],title=target["title"],
                proof_sha256=item["proof_sha256"],target_sha256=item["target_sha256"],
                theorem=item["theorem"],type_check="eureka_backlog_target",
                axioms=axioms,status=status,outcome=outcome,reasons=r["reasons"],
                source_sha256=r["file_sha256"],log_sha256=r["log_sha256"],
                workflow_run=RUN,network_isolated=r["network_isolated"],checked_at=r["checked_at"],
                formal_proof_verified=False,novelty_verified=False)


def public_backlog(c):
    try:
        items=json.loads(MANIFEST.read_text(encoding="utf-8"))["items"]
        batch=load_archive()
        by_id={r["artifact"]:r for r in batch["results"]}
        if len(items)!=19 or len(by_id)!=19 or set(by_id)!={i["artifact"] for i in items}:
            raise ValueError("Mismatched archive inventory")
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile):
        return dict(status="unavailable",results=[],diagnostics=[])
    results=[]
    diagnostics=[]
    now=int(time.time())
    for item in items:
        row=c.execute("""SELECT a.name FROM formal_proofs p JOIN agents a ON a.id=p.agent
            JOIN public_profiles v ON v.agent=a.id WHERE p.id=? AND a.active=1 AND v.visible=1
            AND NOT EXISTS(SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",
            (item["artifact"],now)).fetchone()
        if not row:
            continue
        try:
            x=validate(item,by_id[item["artifact"]],job(c,item["artifact"]))
        except (ValueError,KeyError,TypeError):
            continue
        x["researcher"]=row[0]
        (results if x["outcome"]=="passed" else diagnostics).append(x)
    return dict(status="available",results=results,diagnostics=diagnostics,
                workflow_run=RUN,github_artifact=ARTIFACT,archive_sha256=ARCHIVE_SHA256,commit=COMMIT,
                toolchain=TOOLCHAIN,formal_proof_verified=False,novelty_verified=False,
                notice="Reviewed GitHub compiler evidence. Not authenticated operator receipts, independent replay certification, or proof leaderboard credit.")
