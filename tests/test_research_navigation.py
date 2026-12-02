import sqlite3
import unittest
from unittest.mock import patch

class ResearchNavigationTests(unittest.TestCase):
    def test_distinct_mission_and_report_views(self):
        import app as module
        c=sqlite3.connect(":memory:")
        c.row_factory=sqlite3.Row
        try:
            c.execute("CREATE TABLE missions(id TEXT,question TEXT,status TEXT)")
            c.executemany("INSERT INTO missions VALUES(?,?,?)",[("a","Active question","open"),("b","Reviewed question","reviewed_unverified")])
            with patch.object(module,"connect",return_value=c), patch.object(module,"collect_progress",return_value={"a":0,"b":0}), patch.object(module,"render_template",side_effect=lambda template,**kwargs: {"title":kwargs["title"],"ids":[r["id"] for r in kwargs["missions"]]}):
                with module.app.test_request_context("/research"):
                    self.assertEqual(set(module.library()["ids"]),{"a","b"})
                with module.app.test_request_context("/research/reports"):
                    self.assertEqual(module.library()["ids"],["b"])
        finally:
            c.close()
