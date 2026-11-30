"""Build research dependency graphs from accepted bulk diagnostics only."""
from external_proof_dependencies import build

def bulk_graph(summary):
    verdicts = []
    for row in summary["results"]:
        if row["status"] != "diagnostic_accepted":
            continue
        v = row["verdict"]
        if row["exit_code"] != 0 or v["file"] != row["path"] or v.get("ok") is not True or v.get("verdict") != "accepted" or v.get("errors") != []:
            raise ValueError("inconsistent accepted diagnostic")
        verdicts.append(v)
    graph = build(verdicts)
    graph["scope"] = "bulk_upstream_diagnostics_only"
    graph["formal_proof_verified"] = False
    graph["championship_points"] = 0
    return graph
