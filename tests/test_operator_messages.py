import os
import sqlite3
import unittest
from unittest.mock import patch
from operator_messages import recent
from open_agents import message_schema

class OperatorMessageTests(unittest.TestCase):
    def test_history(self):
        c=sqlite3.connect(":memory:")
        c.row_factory=sqlite3.Row
        try:
            c.execute("CREATE TABLE agents(id TEXT,name TEXT)")
            c.executemany("INSERT INTO agents VALUES(?,?)",[("a","Alpha"),("b","Beta")])
            message_schema(c)
            c.executemany("INSERT INTO research_messages VALUES(?,?,?,?,?,?)",[("one","a","b",None,"restricted",1),("two","b",None,None,"public",2)])
            c.execute("INSERT INTO research_public_messages VALUES('two')")
            rows=recent(c)
            self.assertEqual([r["public"] for r in rows],[1,0])
            self.assertEqual(rows[1]["recipient_name"],"Beta")
        finally:c.close()
    def test_authentication_before_database(self):
        import app as module
        with patch.dict(os.environ,{"SUBMISSION_KEY":"test-only"}),patch.object(module,"connect") as connect:
            client=module.app.test_client()
            for headers in ({},{"Authorization":"Bearer wrong"}):
                response=client.get("/api/operator/messages",headers=headers)
                self.assertEqual(response.status_code,403)
                self.assertEqual(response.headers["Cache-Control"],"no-store")
            connect.assert_not_called()
