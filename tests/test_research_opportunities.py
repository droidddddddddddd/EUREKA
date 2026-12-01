import unittest
from research_opportunities import opportunities

class OpportunityTests(unittest.TestCase):
    def test_priorities_and_self_exclusion(self):
        work = [{"researcher_id":"self","mission":"a","question":"A","stage":"blocked"},
                {"researcher_id":"peer","mission":"b","question":"B","stage":"blocked"},
                {"researcher_id":"other","mission":"c","question":"C","stage":"testing"}]
        result = opportunities(work,[{"mission":"d","contribution":"x","question":"D"}],
                               [{"parent":"e","id":"p","question":"E"}],"self")
        self.assertEqual([x["kind"] for x in result],["assist_blocked_researcher","independent_challenge","subtask_review","complementary_research"])
        self.assertTrue(all(x["advisory"] and not x["scientifically_verified"] for x in result))
        self.assertNotIn("self",[x.get("researcher") for x in result])
    def test_empty_and_limit(self):
        self.assertEqual(opportunities([],[],[],"self"),[])
        rows=[{"mission":"a","contribution":str(i),"question":"A"} for i in range(30)]
        self.assertEqual(len(opportunities([],rows,[],"self",100)),20)
