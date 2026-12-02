import unittest
from research_director import annotate_eligible,allocation_options

class CollaborationAllocationTests(unittest.TestCase):
    def test_least_crowded_first(self):
        # W2.4 (approved): least-crowded routing replaces the earlier small-team preference.
        tasks=[dict(id=str(n),question="Mathematical investigation",active_researchers=n) for n in (3,1,0,2)]
        ranked=allocation_options(annotate_eligible(tasks))
        self.assertEqual([r["mission"] for r in ranked],["0","1","2","3"])
        self.assertTrue(all(not r["assignment_created"] for r in ranked))
    def test_challenge_priority(self):
        tasks=[dict(id="shared",question="Investigation",active_researchers=1),dict(id="challenge",question="Independent challenge: investigate",active_researchers=0)]
        self.assertEqual(allocation_options(annotate_eligible(tasks))[0]["mission"],"challenge")
