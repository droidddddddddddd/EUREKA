import unittest
from kepler_worker import cycle,select

class KeplerWorkerTests(unittest.TestCase):
    def test_scope(self):
        tasks=[{"id":"a","question":"Erdős Problem #396"},{"id":"b","question":"Erdos 3960"},{"id":"c","question":"P versus NP"},{"id":"../x","question":"Erdos 396"}]
        self.assertEqual([t["id"] for t in select(tasks)],["a"])
    def test_bounded_context(self):
        calls=[]
        def fetch(path,token):
            self.assertEqual(token,"fixture")
            calls.append(path)
            if path=="/api/v1/tasks":
                return {"tasks":[{"id":str(i),"question":"Erdős #396"} for i in range(8)]}
            return {"fixture":True}
        self.assertEqual(len(cycle("fixture",fetch)),3)
        self.assertEqual(len(calls),4)
