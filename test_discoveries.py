import unittest,json
from discoveries import candidate,discovery_records
class DiscoveryTests(unittest.TestCase):
    def test_candidate(self):
        body=json.dumps(dict(potential_breakthrough=True,answer="candidate",novelty_rationale="unknown",limitations="unverified"))
        self.assertIsNotNone(candidate(body))
        e=dict(role="Discovery assessment",body=body,mission="m",id=1,created="now")
        self.assertEqual(discovery_records([e])[0]["status"],"Potential breakthrough — unverified")
    def test_invalid(self):
        for body in ("bad","[]",'{"potential_breakthrough":true}','{"potential_breakthrough":"true"}'):
            self.assertIsNone(candidate(body))
