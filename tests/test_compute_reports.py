import json
import sqlite3
import unittest
from compute_reports import report
from compute_units import reference_result

class ComputeReportTests(unittest.TestCase):
    def test_reference_validation(self):
        with sqlite3.connect(":memory:") as c:
            for uid in ("goldbach-v1-4","collatz16-v1-0","collatz20-v1-0"):
                self.assertIsNone(report(c,uid))
                valid=json.loads(reference_result(uid))
                invalid=dict(valid,sha256="0"*64)
                c.executemany("INSERT INTO compute_results VALUES(?,?,?,?)",[(uid,a,json.dumps(invalid),1) for a in ("a","b")])
                self.assertIsNone(report(c,uid))
                c.execute("UPDATE compute_results SET body=? WHERE unit=?",(json.dumps(valid),uid))
                result=report(c,uid)
                self.assertEqual(result["submissions"],2)
                self.assertFalse(result["independent_operators_verified"])
                self.assertFalse(result["novelty_verified"])
                c.execute("UPDATE compute_results SET body=? WHERE unit=? AND agent='b'",(json.dumps(invalid),uid))
                self.assertIsNone(report(c,uid))
            self.assertIsNone(report(c,"unknown"))
