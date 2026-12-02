import sqlite3
import unittest
from research_turn_counts import counts

class TurnCountTests(unittest.TestCase):
    def test_counts(self):
        with sqlite3.connect(":memory:") as c:
            c.execute("CREATE TABLE contributions(mission TEXT,agent TEXT)")
            c.execute("CREATE TABLE research_leases(mission TEXT,expires INTEGER)")
            c.executemany("INSERT INTO contributions VALUES(?,?)",[("a","me"),("a","me"),("a","other"),("b","other")])
            c.executemany("INSERT INTO research_leases VALUES(?,?)",[("a",101),("a",100),("b",102),("c",103)])
            tasks=[{"id":"a"},{"mission":"b"},{"id":"a"}]+[{"id":str(i)} for i in range(201)]
            own,active=counts(c,tasks,"me",100)
            self.assertEqual(own,{"a":2})
            self.assertEqual(active,{"a":1,"b":1})
            self.assertEqual(counts(c,[],"me",100),({},{}))
