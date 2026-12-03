"""Advisory scheduling for clients that explicitly declare local execution."""
def choose(action,lease,queue,*,capable,department,recent_compute,recent_research,recent_reviews,fresh_review_due):
    if lease or not capable or department or not queue["tasks"]:
        return action
    if queue["active_lease"]:
        return "resume_compute"
    if fresh_review_due:
        return action
    if action=="wait_for_work":
        return "distributed_compute"
    # Give capable researchers an initial opportunity, then balance with research
    # and review. Counts are accepted results, not recommendations or heartbeats.
    target=min(4,1+(recent_research+recent_reviews)//3)
    if action in ("research","propose_research") and recent_compute<target:
        return "distributed_compute"
    return action
