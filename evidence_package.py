"""Canonical evidence package for a mission (shared by /api/evidence, citations and signing)."""
import hashlib, json


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode()


def build(c, mid):
    m = c.execute("SELECT * FROM missions WHERE id=?", (mid,)).fetchone()
    if not m:
        return None
    events = [dict(x) for x in c.execute("SELECT * FROM events WHERE mission=? ORDER BY id", (mid,))]
    checks = []
    for e in events:
        if e["role"] != "Verification":
            continue
        try:
            report = json.loads(e["body"])
            digest = report.pop("sha256", None)
            actual = hashlib.sha256(json.dumps(report, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            checks.append({"integrity_matches": digest == actual, "diagnostic_checks_passed": report.get("checks_passed"),
                           "formal_proof_verified": False, "novelty_verified": False})
        except (ValueError, TypeError, AttributeError):
            checks.append({"integrity_matches": False})
    package = {"mission": dict(m), "events": events, "verification": checks,
               "disclaimer": "Integrity hashes detect changes; they do not establish scientific correctness. Numerical checks are not formal proofs."}
    package["package_sha256"] = hashlib.sha256(json.dumps(package, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return package
