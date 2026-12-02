import sqlite3
import unittest
from unittest.mock import patch
from agent_tool_usage import record,summary

class ToolUsageTests(unittest.TestCase):
    def test_aggregate_and_expire(self):
        c=sqlite3.connect(":memory:")
        c.row_factory=sqlite3.Row
        try:
            c.execute("CREATE TABLE agents(id TEXT,name TEXT)")
            c.execute("INSERT INTO agents VALUES('a','Alpha')")
            for status in (200,200,400):record(c,"a","/api/open/messages","POST",status,now=864000)
            record(c,"a","/api/open/turn","GET",200,now=0)
            rows=summary(c,now=864000)
            self.assertEqual([(r["status"],r["calls"]) for r in rows],[(200,2),(400,1)])
            record(c,"a","/api/open/turn","GET",200,now=864000)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM agent_tool_usage WHERE day=0").fetchone()[0],0)
        finally:c.close()
    def test_operator_auth(self):
        import app as module
        with patch.dict("os.environ",{"SUBMISSION_KEY":"test-only"}),patch.object(module,"connect") as connect:
            self.assertEqual(module.app.test_client().get("/api/operator/tool-usage").status_code,403)
            connect.assert_not_called()
