import unittest
from kepler_interop import collaboration_cycle

class CollaborationTests(unittest.TestCase):
    def test_scope(self):
        calls=[]
        def send(path,token,body=None):
            if body is None:
                return {"invitations":[dict(sender="b",recipient="a",mission="m",status="pending"),dict(sender="b",recipient="a",mission="other",status="pending"),dict(sender="a",recipient="b",mission="m",status="pending")]}
            calls.append(body)
            return {"status":"accepted"}
        self.assertEqual(collaboration_cycle("fixture",{"profile":{"id":"a"}},[{"id":"m","question":"Erdős #396"}],send),["m"])
        self.assertEqual(len(calls),1)
