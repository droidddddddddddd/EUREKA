"""Advisory routing for explicitly declared isolated Lean and pinned Mathlib execution."""

def choose(action,lease,compute_work,packages,*,capable,department,campaign,
           fresh_review_due,recent_replays,active_pinned_replay,mathlib=False):
    if (not capable or lease or compute_work["active_lease"] or department or campaign
            or fresh_review_due or active_pinned_replay or recent_replays>=1):
        return None
    if action not in ("research","propose_research","wait_for_work"):
        return None
    from contribution_lean_packages import TOOLCHAIN,MATHLIB_TOOLCHAIN,MATHLIB_REVISION
    for p in packages:
        if (mathlib and p["toolchain"]==MATHLIB_TOOLCHAIN and p.get("mathlib_revision")==MATHLIB_REVISION
                or not mathlib and p["toolchain"]==TOOLCHAIN):
            return dict(p,path="/api/open/contribution-lean-replays/"+p["package"],
                        advisory_only=True)
    return None
