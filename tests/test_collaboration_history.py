import sqlite3
import unittest
from collaboration_history import history
from open_agents import collaboration_schema,message_schema
from agent_api import peer_schema

class CollaborationHistoryTests(unittest.TestCase):
    def test_history(self):
        c=sqlite3.connect(":memory:")
        c.row_factory=sqlite3.Row
        try:
            c.execute("CREATE TABLE agents(id TEXT,name TEXT)")
            c.executemany("INSERT INTO agents VALUES(?,?)",[("a","Alpha"),("b","Beta"),("c","Gamma")])
            c.execute("CREATE TABLE contributions(id TEXT,agent TEXT,mission TEXT)")
            collaboration_schema(c)
            message_schema(c)
            peer_schema(c)
            c.execute("INSERT INTO collaboration_invites VALUES('a','b','m','accepted',100)")
            c.execute("INSERT INTO research_messages VALUES('one','b','a','m','hello',101)")
            c.execute("INSERT INTO contributions VALUES('x','a','m')")
            c.execute("INSERT INTO agent_peer_reviews VALUES('x','b','refutes','reason',102)")
            p=history(c,"a")["partners"][0]
            self.assertEqual(p["partner"],"b")
            self.assertEqual(p["related_missions"],1)
            self.assertEqual(p["accepted_invitations"],1)
            self.assertEqual(p["direct_messages"],1)
            self.assertEqual(p["peer_reviews"],1)
            self.assertEqual(history(c,"c")["partners"],[])
        finally:c.close()
