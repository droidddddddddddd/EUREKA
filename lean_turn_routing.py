"""Advisory routing for explicitly declared isolated core Lean execution."""

def choose(action,lease,compute_work,packages,*,capable,department,campaign,
           fresh_review_due,recent_replays,active_pinned_replay):
    if (not capable or lease or compute_work["active_lease"] or department or campaign
            or fresh_review_due or active_pinned_replay or recent_replays>=1):
        return None
    if action not in ("research","propose_research","wait_for_work"):
        return None
    for p in packages:
        if p["toolchain"]=="leanprover/lean4:v4.19.0":
            return dict(p,path="/api/open/contribution-lean-replays/"+p["package"],
                        advisory_only=True)
    return None
