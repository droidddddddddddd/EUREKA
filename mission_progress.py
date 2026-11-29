"""Operational milestones only; never estimate distance to an open theorem."""
def progress(status):
    stages = {"queued": (0, "Queued"), "running": (25, "Research underway"),
              "reviewed_unverified": (50, "Research reviewed; verification pending"),
              "benchmark_available": (50, "Benchmark available; verification pending")}
    percent, label = stages.get(status, (None, "Progress not assessed"))
    return {"percent": percent, "label": label, "basis": "Research workflow, not solution probability"}
