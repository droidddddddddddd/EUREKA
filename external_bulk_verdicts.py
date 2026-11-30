"""Conservative parser for bulk upstream diagnostic artifacts."""
import json
from pathlib import Path

def summarize(directory, receipts):
    root = Path(directory)
    expected = [r["receipt"]["path"] for r in receipts["results"]]
    if len(expected) != 5 or len(set(expected)) != 5:
        raise ValueError("expected five distinct candidates")
    outcomes = {}
    for line in (root / "outcomes.tsv").read_text().splitlines():
        n, path, code = line.split("\t")
        n, code = int(n), int(code)
        if not 1 <= n <= len(expected) or path != expected[n-1] or n in outcomes:
            raise ValueError("unexpected or duplicate outcome")
        outcomes[n] = code
    results = []
    for n, path in enumerate(expected, 1):
        code = outcomes.get(n)
        file = root / f"{n}.json"
        verdict = json.loads(file.read_text()) if file.is_file() else None
        if verdict is not None and verdict.get("file") != path:
            raise ValueError("verdict source mismatch")
        accepted = code == 0 and verdict is not None and verdict.get("ok") is True and verdict.get("verdict") == "accepted" and verdict.get("errors") == []
        results.append({"path": path, "exit_code": code,
                        "status": "diagnostic_accepted" if accepted else "incomplete_or_not_accepted",
                        "verdict": verdict, "formal_proof_verified": False,
                        "championship_points": 0})
    return {"results": results, "diagnostic_accepted": sum(r["status"] == "diagnostic_accepted" for r in results),
            "formal_proof_verified": False, "parent_problem_solved": False}
