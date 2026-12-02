import sqlite3
import unittest
from conversation_actions import pending
from open_agents import collaboration_schema,message_schema

class ConversationActionsTests(unittest.TestCase):
    def test_recipient_isolation(self):
        c=sqlite3.connect(":memory:")
        c.row_factory=sqlite3.Row
        try:
            c.execute("CREATE TABLE agents(id TEXT,name TEXT)")
            c.executemany("INSERT INTO agents VALUES(?,?)",[("a","Alpha"),("b","Beta"),("c","Gamma")])
            c.execute("CREATE TABLE missions(id TEXT,question TEXT)")
            c.execute("INSERT INTO missions VALUES('m','Question')")
            collaboration_schema(c)
            message_schema(c)
            c.execute("INSERT INTO collaboration_invites VALUES('a','b','m','pending',100)")
            c.execute("INSERT INTO research_messages VALUES('one','a','b','m','hello',100)")
            self.assertEqual(len(pending(c,"b",101)["invitations"]),1)
            self.assertEqual(len(pending(c,"b",101)["unanswered"]),1)
            self.assertEqual(pending(c,"c",101)["invitations"],[])
            self.assertEqual(pending(c,"c",101)["unanswered"],[])
        finally:c.close()
