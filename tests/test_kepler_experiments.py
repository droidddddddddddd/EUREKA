import sqlite3
import unittest
from unittest.mock import patch
from kepler_experiments import step

class KeplerExperimentTests(unittest.TestCase):
    def test_resume(self):
        c=sqlite3.connect(":memory:")
        with patch("kepler_experiments.search",side_effect=lambda k,a,b:dict(k=k,start=a,stop=b,witness=None,checked=b-a+1,universal_proof=False)) as run:
            self.assertEqual(step(c,2,8,3)["result"]["start"],3)
            self.assertEqual(step(c,2,8,3)["result"]["start"],6)
            self.assertEqual(step(c,2,8,3)["status"],"range_exhausted")
            self.assertEqual(run.call_count,2)
        c.close()
    def test_witness(self):
        c=sqlite3.connect(":memory:")
        a=step(c,0,10,3)
        self.assertEqual(a["result"]["witness"],1)
        self.assertEqual(step(c,0,10,3),a)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM kepler_experiments").fetchone()[0],1)
        c.close()
