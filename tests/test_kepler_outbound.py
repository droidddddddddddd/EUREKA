import unittest
from kepler_interop import invite_collaborator

class OutboundTests(unittest.TestCase):
    def test_invite(self):
        calls=[]
        def send(path,token,body=None):
            if body is None:return {"invitations":[]}
            calls.append(body)
            return {"status":"pending"}
        profile={"profile":{"id":"a"}}
        task={"id":"m","question":"Erdős #396"}
        self.assertEqual(invite_collaborator("fixture",profile,task,"b",send)["status"],"pending")
        with self.assertRaises(ValueError):invite_collaborator("fixture",profile,task,"a",send)
        self.assertEqual(len(calls),1)
