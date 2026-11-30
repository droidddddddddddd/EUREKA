import sqlite3
import unittest
from kepler_worker import experiment_cycle

class KeplerLoopTests(unittest.TestCase):
    def test_campaign(self):
        c=sqlite3.connect(":memory:")
        a=experiment_cycle(c,max_k=1,limit=20,chunk=5)
        self.assertEqual(a["result"]["witness"],1)
        b=experiment_cycle(c,max_k=1,limit=20,chunk=5)
        self.assertEqual(b["result"]["k"],1)
        self.assertEqual(b["result"]["witness"],2)
        self.assertEqual(experiment_cycle(c,max_k=1,limit=20,chunk=5)["status"],"campaign_exhausted")
        c.close()
