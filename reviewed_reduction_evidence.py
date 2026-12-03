"""Read-only evidence for one reviewed, known-result reduction.

This is not a general receipt intake, a claim of mathematical novelty,
or a certificate of the parent conjecture. No arbitrary draft is executed.
"""
import hashlib
import json
from pathlib import Path

from proof_lab import catalog, TOOLCHAIN

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "proofs/reductions/DivisibilityFactor.lean"
RECEIPT = ROOT / "proofs/reductions/DivisibilityFactor.receipt.json"
PREMISE = "proof-lab-v1-dvd-prefix"
CONCLUSION = "proof-lab-v1-dvd-factor"
ERDOS_396 = "c02acf50-27a6-50a0-8377-aca8870b3a04"
RUN = 47001364543
ARCHIVE = "656c0f4c03ef4740db70d7915bf74bc5d8c5ff0196a78001abb360effc500963"
REVISION = "cd2960eaa5a58eb54ccc36c8421a3b8ccd4c197e"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def evidence(source=None, archive=None):
    try:
        source = SOURCE.read_bytes() if source is None else source
        archive = json.loads(RECEIPT.read_text(encoding="utf-8")) if archive is None else archive
        r = archive["receipt"]
        targets = {t["mission"]:t for t in catalog()}
        p, q = targets[PREMISE], targets[CONCLUSION]
        expected = ("-- Known-result calibration: this conditional reduction is not a proof of Erdős #396.\n"
                    "-- The premise is precisely the pinned prefix restriction target.\n"
                    "-- The conclusion is precisely the pinned factor obstruction target.\n"
                    "theorem eureka_factor_reduction :\n"
                    "    (" + p["target"] + ") →\n"
                    "    (" + q["target"] + ") := by\n"
                    "  intro hprefix a b c hn hab\n"
                    "  exact hn (hprefix a b c hab)\n").encode()
        if (source != expected or archive["workflow_run"] != RUN or archive["archive_sha256"] != ARCHIVE
                or archive["github_artifact"] != 15668364738 or r["commit"] != REVISION
                or r["file"] != "proofs/reductions/DivisibilityFactor.lean"
                or r["file_sha256"] != digest(source) or r["toolchain"] != TOOLCHAIN
                or r["lean_version"] != "Lean (version 4.19.0, x86_64-unknown-linux-gnu, commit 6caaee842e94, Release)"
                or r["network_isolated"] is not True or r["outcome"] != "passed"
                or r["status"] != "kernel_checked_by_ci" or r["reasons"] != []
                or r["theorems"] != [{"axioms": [], "name":"eureka_factor_reduction"}]
                or r["log_tail"] != "'eureka_factor_reduction' does not depend on any axioms\n"
                or r["log_sha256"] != digest(r["log_tail"].encode())):
            raise ValueError("Reduction evidence mismatch")
        return dict(status="kernel_checked_conditional_reduction", premise=p, conclusion=q,
                    premise_sha256=digest(p["target"].encode()), conclusion_sha256=digest(q["target"].encode()),
                    workflow_run=RUN, archive_sha256=ARCHIVE, revision=REVISION,
                    source_sha256=r["file_sha256"], toolchain=TOOLCHAIN, axioms=[],
                    network_isolated=True, implication_kernel_checked=True,
                    premise_established_by_this_receipt=False, parent_problem_solved=False,
                    formal_proof_verified=False, novelty_verified=False,
                    notice="Known mathematical implication only; neither premise nor Erdős #396 is established by this receipt.")
    except (OSError, ValueError, KeyError, TypeError):
        return dict(status="unavailable", implication_kernel_checked=False,
                    parent_problem_solved=False, formal_proof_verified=False, novelty_verified=False)


def for_mission(mid):
    if mid not in (PREMISE, CONCLUSION, ERDOS_396):
        return None
    return evidence()
