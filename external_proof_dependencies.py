"""Conservative dependency graph for external mathematical diagnostics."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "external/lefttosolve"

def build(verdicts):
    nodes, edges = {}, set()
    for v in verdicts:
        path = v["file"]
        prerequisite = v.get("prerequisite")
        if not path.startswith("proofs/") or not path.endswith(".lean"):
            raise ValueError("Invalid proof path")
        if prerequisite and (not prerequisite.startswith("reductions/") or not prerequisite.endswith(".lean")):
            raise ValueError("Invalid prerequisite path")
        if path in nodes and nodes[path]["status"] != "unverified":
            raise ValueError("Duplicate diagnostic")
        nodes[path] = dict(path=path, status="diagnostic_accepted" if v.get("ok") is True and v.get("verdict") == "accepted" else "diagnostic_not_accepted", target=v.get("target"), independently_certified=False)
        if prerequisite:
            nodes.setdefault(prerequisite, dict(path=prerequisite,status="unverified",independently_certified=False))
            edges.add((path, prerequisite))
    return dict(nodes=[nodes[k] for k in sorted(nodes)], edges=[dict(proof=p, prerequisite=q) for p,q in sorted(edges)], unresolved_prerequisites=sorted({q for _,q in edges if not nodes[q]["independently_certified"]}), parent_problem_solved=False)

def pilot_graph():
    return build([json.loads((ROOT / "verification-pilot-verdict.json").read_text(encoding="utf-8"))])
