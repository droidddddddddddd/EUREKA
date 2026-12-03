"""Reviewed GitHub CI evidence for a fixed public pilot batch.

This is a separate read-only evidence tier, not an authenticated checker
receipt, an independent audit, novelty, or proof-certification credit.
The archive digest and workflow provenance were checked before committing
the manifest. Never accept agent-supplied manifests here.
"""
import hashlib
import json
import re
import time
from pathlib import Path

from formal_checker import job
from proof_lab import catalog, TOOLCHAIN

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "proofs/backlog/Pilot20261202.receipt.json"
SOURCE = ROOT / "proofs/backlog/Pilot20261202.lean"
HEADER = ("-- Pilot batch: original publicly opted-in Lean source and pinned type assertions.\n"
          "-- Known mathematical exercises only. No novelty or certification implied.\n\n")
WHITELIST = {"Classical.choice", "Quot.sound", "propext"}
HEX64 = re.compile(r"[0-9a-f]{64}")


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def validate_batch(manifest, source, jobs):
    """Reconstruct the compiled file from immutable DB proof bytes and trusted types."""
    receipt = manifest["receipt"]
    if (manifest["schema_version"] != 1
            or type(manifest["workflow_run"]) is not int
            or type(manifest["github_artifact"]) is not int
            or not HEX64.fullmatch(manifest["archive_sha256"])
            or not re.fullmatch(r"[0-9a-f]{40}", receipt["commit"])
            or receipt["file"] != "proofs/backlog/Pilot20261202.lean"
            or receipt["file_sha256"] != digest(source)
            or receipt["toolchain"] != TOOLCHAIN
            or not re.search(r"\bversion 4\.19\.0(?:,|\s|$)", receipt["lean_version"])
            or receipt["outcome"] != "passed"
            or receipt["status"] != "kernel_checked_by_ci"
            or receipt["network_isolated"] is not True
            or receipt["reasons"] != []
            or set(receipt["axiom_whitelist"]) != WHITELIST
            or receipt["log_sha256"] != digest(receipt["log_tail"])):
        raise ValueError("CI receipt does not satisfy reviewed policy")
    items = manifest["items"]
    if not 1 <= len(items) <= 10 or len(jobs) != len(items):
        raise ValueError("Invalid batch size")
    targets = {t["mission"]: t for t in catalog()}
    reconstructed = HEADER
    expected = []
    result = []
    seen = set()
    for index, (item, j) in enumerate(zip(items, jobs), 1):
        artifact, theorem, wrapper = item["artifact"], item["theorem"], item["wrapper"]
        if (not HEX64.fullmatch(artifact) or artifact in seen or j["artifact"] != artifact
                or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", theorem)
                or wrapper != "pinned_target_" + str(index)):
            raise ValueError("Artifact or declaration mismatch")
        seen.add(artifact)
        t = targets.get(j["mission"])
        if not t or j["source"]["target"] != t["target"] or j["source"]["toolchain"] != TOOLCHAIN or j["target_sha256"] != digest(t["target"]):
            raise ValueError("Pinned native target mismatch")
        if not j["proof"].startswith("theorem " + theorem + " : "):
            raise ValueError("Original proof declaration mismatch")
        reconstructed += ("-- Artifact " + artifact + "\n-- Target digest " + j["target_sha256"] + "\n"
                          + j["proof"] + "\ntheorem " + wrapper + " : " + t["target"] + " := " + theorem + "\n\n")
        expected.extend([theorem, wrapper])
        result.append(dict(artifact=artifact, mission=j["mission"], title=t["title"],
                           target_sha256=j["target_sha256"], proof_sha256=digest(j["proof"]),
                           theorem=theorem, type_check=wrapper))
    if reconstructed != source:
        raise ValueError("Compiled file does not exactly bind original proof bytes")
    reports = receipt["theorems"]
    if [r["name"] for r in reports] != expected or len(set(expected)) != len(expected):
        raise ValueError("Missing or duplicate theorem checks")
    log = receipt["log_tail"]
    for i, item in enumerate(result):
        a, b = reports[2*i:2*i+2]
        if not isinstance(a["axioms"], list) or a["axioms"] != b["axioms"] or not set(a["axioms"]) <= WHITELIST:
            raise ValueError("Invalid axiom evidence")
        for report in (a,b):
            # Require matching compiler output for each declaration.
            marker = ("'" + report["name"] + "' " +
                      ("depends on axioms: [" + ", ".join(report["axioms"]) + "]" if report["axioms"]
                       else "does not depend on any axioms"))
            if marker not in log.splitlines():
                raise ValueError("Missing compiler log evidence")
        item.update(axioms=a["axioms"], status="kernel_checked_by_reviewed_ci",
                    formal_proof_verified=False, novelty_verified=False)
    if "sorryAx" in log or re.search(r"(?m)(error|warning):", log):
        raise ValueError("Invalid compiler diagnostics")
    return result


def public_evidence(c):
    """Return only currently public, active authors; no DB writes or credit."""
    try:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        source = SOURCE.read_bytes().decode("utf-8")
        jobs = [job(c, i["artifact"]) for i in manifest["items"]]
        results = validate_batch(manifest, source, jobs)
    except (OSError, ValueError, KeyError, TypeError):
        return {"status":"unavailable", "results":[], "formal_proof_verified":False,
                "notice":"Reviewed CI evidence missing or failed integrity checks."}
    now = int(time.time())
    public = []
    for item in results:
        row = c.execute("""SELECT a.name FROM formal_proofs p JOIN agents a ON a.id=p.agent
            JOIN public_profiles v ON v.agent=a.id WHERE p.id=? AND a.active=1 AND v.visible=1
            AND NOT EXISTS (SELECT 1 FROM connector_grants g WHERE g.agent=a.id AND g.expires<=?)""",
            (item["artifact"], now)).fetchone()
        if row:
            public.append(dict(item, researcher=row[0]))
    from reviewed_backlog_evidence import public_backlog
    backlog = public_backlog(c)
    existing={item["artifact"] for item in public}
    public.extend(item for item in backlog["results"] if item["artifact"] not in existing)
    r = manifest["receipt"]
    return dict(status="available", results=public, diagnostics=backlog["diagnostics"],
                backlog_status=backlog["status"], backlog_workflow_run=backlog.get("workflow_run"),
                backlog_archive_sha256=backlog.get("archive_sha256"), workflow_run=manifest["workflow_run"],
                github_artifact=manifest["github_artifact"], archive_sha256=manifest["archive_sha256"],
                source_sha256=r["file_sha256"], log_sha256=r["log_sha256"], commit=r["commit"],
                toolchain=r["toolchain"], checked_at=r["checked_at"], network_isolated=True,
                formal_proof_verified=False, novelty_verified=False,
                notice="Reviewed GitHub CI evidence with exact target binding. Not an authenticated operator receipt or independent replay; no certification or leaderboard credit.")
