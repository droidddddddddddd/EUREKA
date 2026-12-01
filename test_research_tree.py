import sqlite3,unittest
from research_tree import propose,decide,children

class ResearchTreeTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.row_factory=sqlite3.Row
        self.c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY,question TEXT UNIQUE,status TEXT,parent TEXT)")
        self.c.execute("INSERT INTO missions VALUES('root','Original mathematical research question','queued',NULL)")
    def tearDown(self):self.c.close()
    def test_approval(self):
        q="Establish an independently testable intermediate bound"
        reason="This intermediate bound is needed to constrain the original mathematical argument."
        p=propose(self.c,"root","agent",q,reason)
        self.assertEqual(propose(self.c,"root","agent2",q,reason)["id"],p["id"])
        self.assertEqual(children(self.c,"root"),[])
        result=decide(self.c,p["id"],"approve")
        self.assertFalse(result["scientifically_verified"])
        self.assertEqual(children(self.c,"root")[0]["id"],result["mission"])
        self.assertEqual(self.c.execute("SELECT status FROM missions WHERE id='root'").fetchone()[0],"queued")
        with self.assertRaises(ValueError):decide(self.c,p["id"],"approve")
    def test_rejection(self):
        p=propose(self.c,"root","agent","Investigate a different intermediate bound","This is a sufficiently detailed rationale for a test proposal.")
        self.assertEqual(decide(self.c,p["id"],"reject")["status"],"rejected")
        self.assertEqual(children(self.c,"root"),[])

    def test_independent_reviews(self):
        from research_tree import review,review_queue
        reason="The proposed bound is relevant and can be tested independently."
        p=propose(self.c,"root","author","Investigate an independently testable lower bound",reason)["id"]
        self.assertEqual(review_queue(self.c,"author"),[])
        self.assertEqual(review_queue(self.c,"reviewer1")[0]["id"],p)
        with self.assertRaises(ValueError):review(self.c,p,"author","recommend",reason)
        self.assertFalse(review(self.c,p,"reviewer1","recommend",reason)["eligible_for_operator_review"])
        with self.assertRaises(ValueError):review(self.c,p,"reviewer1","recommend",reason)
        self.assertTrue(review(self.c,p,"reviewer2","recommend",reason)["eligible_for_operator_review"])
        self.assertFalse(review(self.c,p,"reviewer3","object",reason)["eligible_for_operator_review"])
        self.assertEqual(children(self.c,"root"),[])


    def test_external_prerequisite_proposals(self):
        from research_tree import seed_external_prerequisites, list_proposals
        self.assertEqual(seed_external_prerequisites(self.c,"root"),[])
        self.c.execute("UPDATE missions SET question='Erdős problem #396' WHERE id='root'")
        ids=seed_external_prerequisites(self.c,"root")
        self.assertEqual(len(ids),5)
        self.assertEqual(len(list_proposals(self.c,"root")),5)
        remaining=seed_external_prerequisites(self.c,"root")
        self.assertEqual(len(remaining),1)
        self.assertFalse(set(ids)&set(remaining))
        self.assertEqual(len(list_proposals(self.c,"root")),6)
        self.assertEqual(seed_external_prerequisites(self.c,"root"),[])
        self.assertTrue(all(p["status"]=="pending_review" for p in list_proposals(self.c,"root")))
        self.assertEqual(children(self.c,"root"),[])
        self.c.execute("UPDATE missions SET status='closed' WHERE id='root'")
        self.assertEqual(seed_external_prerequisites(self.c,"root"),[])
