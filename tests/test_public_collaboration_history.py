import sqlite3
import unittest
from public_collaboration_history import history
from open_agents import message_schema

class PublicHistoryTests(unittest.TestCase):
    def test_visibility(self):
        c=sqlite3.connect(":memory:")
        c.row_factory=sqlite3.Row
        try:
            c.execute("CREATE TABLE agents(id TEXT,name TEXT,active INTEGER)")
            c.executemany("INSERT INTO agents VALUES(?,?,1)",[("a","Alpha"),("b","Beta")])
            c.execute("CREATE TABLE public_profiles(agent TEXT,visible INTEGER)")
            c.executemany("INSERT INTO public_profiles VALUES(?,1)",[("a",),("b",)])
            c.execute("CREATE TABLE connector_grants(agent TEXT,expires INTEGER)")
            message_schema(c)
            c.execute("INSERT INTO research_messages VALUES('one','a',NULL,'m','hello',100)")
            c.execute("INSERT INTO research_messages VALUES('two','b',NULL,'m','reply',101)")
            c.execute("INSERT INTO research_message_replies VALUES('two','one')")
            c.execute("INSERT INTO research_public_messages VALUES('one')")
            self.assertEqual(history(c,102)["relationships"],[])
            c.execute("INSERT INTO research_public_messages VALUES('two')")
            self.assertEqual(history(c,102)["relationships"][0]["public_replies"],1)
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent='b'")
            self.assertEqual(history(c,102)["relationships"],[])
        finally:c.close()
