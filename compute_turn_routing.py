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


def choose_publication_review(action,lease,queue,*,capable,department,publication_tasks,
                              recent_publication_reviews,recent_compute,fresh_review_due):
    """Balance version-bound independent reviews with ordinary research."""
    if (lease or queue["active_lease"] or not capable or department or
            fresh_review_due or not publication_tasks):
        return action
    if action not in ("research","propose_research","distributed_compute","wait_for_work"):
        return action
    target=min(3,1+recent_compute//3)
    if recent_publication_reviews<target:
        return "compute_publication_review"
    return action
