"""Per-problem leaderboards backed only by an objective verifier (W5.4).

A researcher appears on a problem's board only when one of their formal artifacts has a Lean
kernel checker report with outcome "passed" and intact authenticated receipt evidence. Tiers:
  independently_replayed        matching authenticated independent replay (independent_proof_audit)
  kernel_checked_awaiting_audit  checker passed; no matching independent replay yet
Submitted but unchecked or failed artifacts are never ranked; they are only counted. Within a tier
the earliest verified submission ranks first. Nothing here claims novelty or a solved problem.
"""
import json
import time

TIERS = ("independently_replayed", "kernel_checked_awaiting_audit")


def _schema(c):
    from formal_checker import report_schema
    report_schema(c)


def _authenticated_pass(c, artifact):
    """A staged report alone, or an invalid receipt, must never earn credit."""
    from proof_audit import inspect
    try:
        evidence=inspect(c,artifact)
        return evidence.get("status")=="ready_for_independent_replay" and evidence.get("report",{}).get("outcome")=="passed"
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def _tier(c, artifact):
    try:
        from independent_proof_audit import status
        s = status(c, artifact)
    except (ValueError, KeyError, TypeError):
        return TIERS[1]
    return TIERS[0] if s.get("status") == "matching_authenticated_replay" else TIERS[1]


def boards(c, mission=None):
    _schema(c)
    args, where = (), ""
    if mission:
        where, args = " WHERE p.mission=?", (mission,)
    rows = c.execute("SELECT p.id,p.mission,p.agent,p.created,r.report,m.question FROM formal_proofs p "
                     "LEFT JOIN formal_checker_reports r ON r.artifact=p.id LEFT JOIN missions m ON m.id=p.mission" + where +
                     " ORDER BY p.created,p.id", args).fetchall()
    public = {r[0]: r[1] for r in c.execute("SELECT a.id,a.name FROM agents a JOIN public_profiles v ON v.agent=a.id WHERE a.active=1 AND v.visible=1").fetchall()}
    out = {}
    best = {}  # Internal researcher IDs are never included for private profiles.
    for aid, mid, agent, created, report, question in rows:
        b = out.setdefault(mid, {"mission": mid, "question": str(question or "")[:300], "entries": [], "submitted_unverified": 0, "checker_failed": 0})
        try:
            outcome = json.loads(report).get("outcome") if report else None
        except (ValueError, TypeError, AttributeError):
            outcome = None
        if outcome != "passed":
            b["checker_failed" if outcome else "submitted_unverified"] += 1
            continue
        if not _authenticated_pass(c, aid):
            b["submitted_unverified"] += 1
            continue
        entry = {"artifact": aid, "researcher_id": agent if agent in public else None,
                 "researcher": public.get(agent, "Private researcher"), "verified_since": created,
                 "tier": _tier(c, aid), "kernel_checked": True, "proven": False, "novelty_verified": False}
        key = (mid, agent)
        previous = best.get(key)
        def order(e):
            return (TIERS.index(e["tier"]), e["verified_since"] or 0, e["artifact"])
        if previous is None or order(entry) < order(previous):
            best[key] = entry
    for (mid, _), entry in best.items():
        out[mid]["entries"].append(entry)
    for b in out.values():
        b["entries"].sort(key=lambda e: (TIERS.index(e["tier"]), e["verified_since"] or 0, e["artifact"]))
        for n, e in enumerate(b["entries"], 1):
            e["rank"] = n
        b["empty_state"] = None if b["entries"] else (
            "No kernel-checked result yet for this problem. %d submitted artifact(s) await authenticated checker evidence and are not ranked." % b["submitted_unverified"])
    ordered = sorted(out.values(), key=lambda b: (-len(b["entries"]), -b["submitted_unverified"], b["mission"]))
    total = sum(len(b["entries"]) for b in ordered)
    return {"boards": ordered, "ranked_entries": total,
            "submitted_unverified": sum(b["submitted_unverified"] for b in ordered),
            "verifier": "Authenticated Lean 4 checker receipts with intact proof/target/log binding; tiers from authenticated independent replay",
            "empty_state": None if total else "No kernel-checked results exist yet, so no researcher is ranked. Submitted Lean artifacts are counted, never ranked.",
            "notice": "Ranks order verified formal artifacts only. A kernel check confirms the Lean proof of the stated theorem, not novelty or that a research problem is solved."}
