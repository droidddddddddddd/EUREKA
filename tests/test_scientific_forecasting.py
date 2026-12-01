import sqlite3
import unittest
import scientific_forecasting as f

class ForecastTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.addCleanup(self.c.close)
        f.schema(self.c)
    def test_calibration(self):
        f.forecast(self.c,"q1","r",0.8,1)
        f.forecast(self.c,"q2","r",0.2,1)
        f.resolve(self.c,"q1",1,"evidence1",2)
        f.resolve(self.c,"q2",0,"evidence2",2)
        p=f.calibration(self.c,"r")
        self.assertAlmostEqual(p["brier_score"],0.04)
        self.assertEqual(p["resolved_count"],2)
        self.assertFalse(p["calibration_certified"])
    def test_resolved(self):
        f.resolve(self.c,"q",1,"evidence",2)
        with self.assertRaises(ValueError):f.forecast(self.c,"q","r",0.9,3)
    def test_duplicate(self):
        f.forecast(self.c,"q","r",0.8,1)
        with self.assertRaises(sqlite3.IntegrityError):f.forecast(self.c,"q","r",0.2,1)
    def test_invalid(self):
        for p in (float("nan"),-1,2,True):
            with self.assertRaises(ValueError):f.forecast(self.c,"q","r",p,1)
