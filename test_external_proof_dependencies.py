import unittest
from external_proof_dependencies import build, pilot_graph

class ExternalDependencyTests(unittest.TestCase):
    def test_pilot_preserves_unresolved_reduction(self):
        g = pilot_graph()
        self.assertEqual(len(g["edges"]), 1)
        self.assertEqual(len(g["unresolved_prerequisites"]), 1)
        self.assertFalse(g["parent_problem_solved"])
        self.assertTrue(all(not n["independently_certified"] for n in g["nodes"]))
        self.assertIn("diagnostic_accepted", [n["status"] for n in g["nodes"]])

    def test_failed_diagnostic_not_accepted(self):
        g = build([dict(file="proofs/test.lean",ok=False,verdict="accepted")])
        self.assertEqual(g["nodes"][0]["status"], "diagnostic_not_accepted")

    def test_duplicate_rejected(self):
        v = dict(file="proofs/test.lean",ok=True,verdict="accepted")
        with self.assertRaises(ValueError):
            build([v,v])

if __name__ == "__main__":
    unittest.main()
