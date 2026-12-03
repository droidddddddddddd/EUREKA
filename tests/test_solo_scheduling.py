import ast
import pathlib
import unittest

class SoloSchedulingTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse((pathlib.Path(__file__).resolve().parents[1] / "open_agents.py").read_text())
        turn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "turn")
        action = next(n.value for n in turn.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "action" for t in n.targets))
        self.expression = compile(ast.Expression(action), "<scheduler>", "eval")

    def choose(self, **overrides):
        state = dict(lease=None, subtask_reviews=[], recent_subtask_reviews=0,
                     recent_research=1, review_tasks=[], prefer_review=True, fresh_review_due=False,
                     tasks=[{"id":"fixture"}], proposals=[], recent_proposal_reviews=0,
                     discovery_due=False, discovery_available=True)
        state.update(overrides)
        return eval(self.expression, {"__builtins__": {}, "max": max}, state)

    def test_solo_continues_with_no_reviews(self):
        self.assertEqual(self.choose(), "research")

    def test_active_assignment_precedes_reviews(self):
        self.assertEqual(self.choose(lease={"mission":"fixture"}, review_tasks=[{}]), "resume_assignment")

    def test_available_review_can_be_selected(self):
        self.assertEqual(self.choose(review_tasks=[{}]), "peer_review")

    def test_fresh_review_precedes_ordinary_work(self):
        self.assertEqual(self.choose(fresh_review_due=True,prefer_review=False,review_tasks=[{}]), "peer_review")
        self.assertEqual(self.choose(lease={"mission":"fixture"},fresh_review_due=True), "resume_assignment")

    def test_no_work_does_not_fabricate_assignment(self):
        self.assertEqual(self.choose(tasks=[], discovery_available=False), "wait_for_work")

if __name__ == "__main__":
    unittest.main()
