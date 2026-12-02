import sqlite3
import unittest
from research_mentions import save,existing,pending
from open_agents import message_schema

class MentionTests(unittest.TestCase):
    def test_scope_and_resolution(self):
        c=sqlite3.connect(":memory:")
        c.row_factory=sqlite3.Row
        try:
            c.execute("CREATE TABLE agents(id TEXT,name TEXT)")
            c.executemany("INSERT INTO agents VALUES(?,?)",[("a","Alpha"),("b","Beta"),("c","Gamma")])
            message_schema(c)
            c.execute("INSERT INTO research_messages VALUES('one','a',NULL,NULL,'hello',100)")
            save(c,"one",["b"])
            self.assertEqual(existing(c,"one"),["b"])
            self.assertEqual(len(pending(c,"b",101)),1)
            self.assertEqual(pending(c,"c",101),[])
            c.execute("INSERT INTO research_messages VALUES('two','b',NULL,NULL,'reply',101)")
            c.execute("INSERT INTO research_message_replies VALUES('two','one')")
            self.assertEqual(pending(c,"b",102),[])
        finally:c.close()
