import sqlite3
import unittest
from shared_assignment_history import record,history

class SharedAssignmentTests(unittest.TestCase):
    def test_overlap(self):
        c=sqlite3.connect(":memory:")
        c.row_factory=sqlite3.Row
        try:
            c.execute("CREATE TABLE agents(id TEXT,name TEXT)")
            c.executemany("INSERT INTO agents VALUES(?,?)",[("a","Alpha"),("b","Beta"),("c","Gamma")])
            c.execute("CREATE TABLE missions(id TEXT,question TEXT)")
            c.execute("INSERT INTO missions VALUES('m','Question')")
            c.execute("CREATE TABLE research_leases(mission TEXT,agent TEXT,expires INTEGER)")
            c.executemany("INSERT INTO research_leases VALUES(?,?,?)",[("m","a",200),("m","b",200),("m","c",99)])
            record(c,"m","a",100)
            record(c,"m","a",100)
            p=history(c,"a")["shared_assignments"]
            self.assertEqual(len(p),1)
            self.assertEqual(p[0]["partner"],"b")
            self.assertEqual(p[0]["observations"],1)
            self.assertEqual(history(c,"b")["shared_assignments"][0]["partner"],"a")
            self.assertEqual(history(c,"c")["shared_assignments"],[])
        finally:c.close()
