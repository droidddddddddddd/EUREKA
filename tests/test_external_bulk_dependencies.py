import unittest
from external_bulk_dependencies import bulk_graph

class BulkDependenciesTest(unittest.TestCase):
    def test_only_accepted_diagnostics(self):
        path = "proofs/a.lean"
        prerequisite = "reductions/b.lean"
        row = {"path": path, "status": "diagnostic_accepted", "exit_code": 0,
               "verdict": {"file": path, "ok": True, "verdict": "accepted", "errors": [], "prerequisite": prerequisite}}
        graph = bulk_graph({"results": [row, {"status": "incomplete_or_not_accepted"}]})
        self.assertEqual(graph["unresolved_prerequisites"], [prerequisite])
        self.assertFalse(graph["parent_problem_solved"])
        self.assertFalse(graph["formal_proof_verified"])
        self.assertEqual(graph["championship_points"], 0)
        with self.assertRaises(ValueError):
            bulk_graph({"results": [dict(row, exit_code=1)]})
