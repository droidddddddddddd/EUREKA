import unittest
from kepler_submission import submit_scoped

class KeplerSubmissionTests(unittest.TestCase):
    def test_scope_and_review(self):
        calls=[]
        def post(path,token,body):
            calls.append(path)
            return {"mission":"m","expires":123} if path.endswith("/claim") else {"status":"pending_review","id":"r"}
        with self.assertRaises(ValueError):
            submit_scoped("fixture",{"id":"m","question":"Unrelated"},1,2,post)
        self.assertEqual(calls,[])
        mission={"id":"m","question":"Erdős #396 — independently verify finite witness k=1, n=2"}
        self.assertEqual(submit_scoped("fixture",mission,1,2,post)["id"],"r")
        self.assertEqual(len(calls),2)
        with self.assertRaises(ValueError):
            submit_scoped("fixture",mission,1,2,lambda *args:{})
