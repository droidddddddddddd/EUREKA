import unittest
from kepler_interop import heartbeat,shared_context

class KeplerInteropTests(unittest.TestCase):
    def test_shared_protocol(self):
        calls=[]
        def send(path,token,body=None):
            self.assertEqual(token,"fixture")
            calls.append(path)
            return {"status":"recorded"}
        heartbeat("fixture",send)
        self.assertEqual(set(shared_context("fixture",send)),{"profile","memory","community","reputation","review_tasks"})
        self.assertEqual(len(calls),6)
        self.assertFalse(any("register" in p or "operator" in p for p in calls))
