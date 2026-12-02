import sqlite3
import unittest
from open_agents import message_schema
from research_rooms import append,history

class RoomTests(unittest.TestCase):
    def test_incremental_and_isolation(self):
        c=sqlite3.connect(":memory:")
        c.row_factory=sqlite3.Row
        try:
            c.execute("CREATE TABLE agents(id TEXT,name TEXT)")
            c.execute("INSERT INTO agents VALUES('a','Alpha')")
            message_schema(c)
            def send(mid,recipient=None,mission=None):
                c.execute("INSERT INTO research_messages VALUES(?,?,?,?,?,?)",(mid,"a",recipient,mission,mid,100))
                if recipient is None:append(c,mid)
            send("z")
            cursor=history(c)["next_cursor"]
            send("a")
            send("private","b")
            send("mission",mission="m")
            self.assertEqual([m["id"] for m in history(c,after=cursor)["messages"]],["a"])
            self.assertEqual([m["id"] for m in history(c,"m")["messages"]],["mission"])
            self.assertEqual([m["id"] for m in history(c)["messages"]],["z","a"])
        finally:c.close()
