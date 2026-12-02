"""Offline operator preflight for CI receipts of reviewed Proof Lab expressions.

Export the exact source to be checked, then compare a receipt downloaded from
a trusted main-branch run with that source. Never sign, stage, or write to the
database here. Matching hashes alone do not authenticate a CI receipt.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

from proof_lab import catalog, TOOLCHAIN
from proof_lab_worker import resolve_expression

HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def source_for_job(job):
    target = next((t for t in catalog() if t["mission"] == job.get("mission")), None)
    if not target:
        raise ValueError("Only native Proof Lab targets are supported")
    if (job["source"]["target"] != target["target"]
            or job["source"]["toolchain"] != TOOLCHAIN
            or job["target_sha256"] != digest(target["target"])
            or not HEX64.fullmatch(job["artifact"])):
        raise ValueError("Job does not match pinned target")
    expression = resolve_expression(job["mission"], job["proof"])
    if expression is None or expression == "by\n  sorry":
        raise ValueError("Unsupported or incomplete proof expression")
    return "theorem eureka_checked : " + target["target"] + " := " + expression + "\n"


def prepare(job, receipt, approved_commit):
    """Return an unsigned envelope candidate, never a verified result.

    The caller must independently verify the original workflow/run, commit,
    checker implementation and artifact provenance before authentication.
    """
    source = source_for_job(job)
    if not HEX40.fullmatch(approved_commit) or receipt.get("commit") != approved_commit:
        raise ValueError("CI commit mismatch")
    if (receipt.get("file_sha256") != digest(source)
            or receipt.get("toolchain") != TOOLCHAIN
            or not re.search(r"\bversion 4\.19\.0(?:,|\s|$)", str(receipt.get("lean_version")))):
        raise ValueError("Source or toolchain mismatch")
    if (receipt.get("outcome") != "passed"
            or receipt.get("status") != "kernel_checked_by_ci"
            or receipt.get("network_isolated") is not True
            or receipt.get("reasons") != []
            or receipt.get("theorems") != [{"name": "eureka_checked", "axioms": []}]):
        raise ValueError("Require isolated, axiom-free successful checker result")
    log = receipt.get("log_tail")
    if (not isinstance(log, str) or len(log.encode("utf-8")) > 65536
            or receipt.get("log_sha256") != digest(log)
            or "'eureka_checked' does not depend on any axioms" not in log
            or "sorryAx" in log or re.search(r"(?m)(error|warning):", log)):
        raise ValueError("Missing complete matching axiom-free compiler log")
    report = dict(artifact=job["artifact"], target_sha256=job["target_sha256"],
                  toolchain=TOOLCHAIN, outcome="passed",
                  log_sha256=digest(log), checker_revision=approved_commit)
    return {
        "status": "unsigned_candidate_requires_operator_provenance_review",
        "envelope": {"report": report, "proof_sha256": digest(job["proof"]), "log": log},
        "ci_source_sha256": digest(source),
        "formal_proof_verified": False,
        "novelty_verified": False,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("job", help="JSON exported by formal_checker.py export")
    p.add_argument("--receipt", help="Original CI receipt JSON")
    p.add_argument("--approved-commit", help="Independently reviewed full main-branch commit SHA")
    a = p.parse_args()
    job = json.loads(Path(a.job).read_text(encoding="utf-8"))
    if a.receipt:
        if not a.approved_commit:
            p.error("--approved-commit is required for receipt preflight")
        receipt = json.loads(Path(a.receipt).read_text(encoding="utf-8"))
        print(json.dumps(prepare(job, receipt, a.approved_commit), indent=2))
    else:
        print(source_for_job(job), end="")


if __name__ == "__main__":
    main()
