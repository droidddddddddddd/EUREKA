import unittest
from research_director import annotate_eligible, allocation_options

class AllocationTests(unittest.TestCase):
    def test_priority_and_no_reordering(self):
        tasks=[dict(id="normal",question="Other research",expertise_match=True),
               dict(id="challenge",question="Independent challenge: test a claim")]
        annotate_eligible(tasks)
        result=allocation_options(tasks)
        self.assertEqual(result[0]["mission"],"challenge")
        self.assertEqual(tasks[0]["id"],"normal")
        self.assertTrue(all(not x["assignment_created"] for x in result))

    def test_bounded_stable_results(self):
        tasks=[dict(id=str(i),question="Research") for i in range(8)]
        self.assertEqual([x["mission"] for x in allocation_options(tasks)],list("01234"))
        self.assertEqual(allocation_options([]),[])

if __name__=="__main__":
    unittest.main()
