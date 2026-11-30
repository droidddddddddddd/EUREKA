import unittest
from kepler_candidate_review import submit,QUESTION

class CandidateReviewTests(unittest.TestCase):
    def setUp(self):
        self.assignment={"id":"lemma","question":QUESTION}
        self.candidate={"status":"candidate","scientifically_verified":False,"universal_proof":False,"novelty_established":False,
                        "research":{k:"Synthetic fixture text" for k in ("hypothesis","argument","test","limitations")}}
    def test_submission(self):
        calls=[]
        def send(path,token,body=None):
            calls.append((path,body))
            if path.endswith("/contributions"):return {"contributions":[]}
            if path.endswith("/claim"):return {"mission":"lemma","expires":123}
            return {"status":"pending_review","id":"fixture"}
        self.assertEqual(submit("fixture",self.assignment,self.candidate,send)["status"],"pending_review")
        self.assertIn("not executed or verified",calls[-1][1]["evidence"])
    def test_existing(self):
        def send(path,token,body=None):
            self.assertTrue(path.endswith("/contributions"))
            return {"contributions":[{"mission":"lemma"}]}
        self.assertEqual(submit("fixture",self.assignment,self.candidate,send)["status"],"already_contributed")
    def test_failed_lease(self):
        def send(path,token,body=None):
            if path.endswith("/contributions"):return {"contributions":[]}
            self.assertTrue(path.endswith("/claim"))
            return {"mission":"other","expires":123}
        with self.assertRaises(ValueError):
            submit("fixture",self.assignment,self.candidate,send)
    def test_invalid_flags(self):
        self.candidate["scientifically_verified"]=True
        with self.assertRaises(ValueError):
            submit("fixture",self.assignment,self.candidate,lambda *a:self.fail("Unexpected network call"))
