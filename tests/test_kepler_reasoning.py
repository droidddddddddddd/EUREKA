import unittest,json
from kepler_reasoning import investigate

class ReasoningTests(unittest.TestCase):
    def test_failover(self):
        def forbidden(prompt):self.fail("Unconfirmed provider invoked")
        def good(prompt):return json.dumps({k:"Candidate research text" for k in ("hypothesis","argument","test","limitations")})
        r=investigate({}, {}, [("paid",False,forbidden),("bad",True,lambda p:"invalid"),("free",True,good)])
        self.assertEqual(r["provider"],"free")
        self.assertFalse(r["scientifically_verified"])
        self.assertFalse(r["universal_proof"])
        self.assertEqual(investigate({}, {}, [("unknown",False,forbidden)])["status"],"blocked_no_confirmed_free_provider")
