import sqlite3,unittest
from checker_leases import claim,validate
class LeaseTests(unittest.TestCase):
    def test_recovery(self):
        c=sqlite3.connect(":memory:")
        c.execute("CREATE TABLE formal_checker_reports(artifact TEXT PRIMARY KEY)")
        a=claim(c,"a",100)
        self.assertIsNone(claim(c,"a",101))
        validate(c,"a",a["lease_token"],101)
        with self.assertRaises(ValueError):validate(c,"a",a["lease_token"],400)
        b=claim(c,"a",400)
        self.assertEqual(b["attempt"],2)
        with self.assertRaises(ValueError):validate(c,"a",a["lease_token"],401)
        validate(c,"a",b["lease_token"],401)
        c.execute("INSERT INTO formal_checker_reports VALUES('a')")
        self.assertIsNone(claim(c,"a",2000))
    def test_retry_cap(self):
        c=sqlite3.connect(":memory:")
        c.execute("CREATE TABLE formal_checker_reports(artifact TEXT PRIMARY KEY)")
        for now in (100,400,1000):
            self.assertIsNotNone(claim(c,"a",now))
        self.assertIsNone(claim(c,"a",2000))
