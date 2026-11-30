import hashlib
import json
import math
import sqlite3
import unittest
from kepler_evidence import certificate,collect
from kepler_worker import experiment_cycle

class KeplerEvidenceTests(unittest.TestCase):
    def test_certificate(self):
        result=certificate(1,2)
        body=result["body"]
        self.assertEqual(math.comb(4,2)%2,0)
        self.assertEqual(body["valuations"],[{"prime":2,"required":1,"available":1}])
        self.assertEqual(result["sha256"],hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest())
        self.assertFalse(body["universal_proof"])
        self.assertFalse(body["novelty_established"])
        with self.assertRaises(ValueError):certificate(1,3)
    def test_collect(self):
        c=sqlite3.connect(":memory:")
        experiment_cycle(c,max_k=1,limit=20,chunk=5)
        experiment_cycle(c,max_k=1,limit=20,chunk=5)
        self.assertEqual([r["body"]["k"] for r in collect(c)],[0,1])
        c.close()
