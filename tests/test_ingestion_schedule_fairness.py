import sqlite3
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from continuous_ingestion_schedule import tick

class ScheduleFairnessTests(unittest.TestCase):
    def test_order_and_error(self):
        c=sqlite3.connect(":memory:")
        try:
            c.execute("CREATE TABLE continuous_request_budget(source TEXT,started INTEGER)")
            c.execute("INSERT INTO continuous_request_budget VALUES('openai_math',100)")
            calls=[]
            def run(c,source,query):
                calls.append(source)
                if source=="openai_math":raise HTTPError("https://example.org",403,"forbidden",{},None)
                return {"status":"fixture"}
            with patch.dict("os.environ",{"CONTINUOUS_RESEARCH_ENABLED":"1","CONTINUOUS_RESEARCH_PUBLIC_QUERY":"public topic"}),patch("continuous_ingestion_schedule.schema"),patch("continuous_ingestion_schedule.run",side_effect=run):
                result=tick(c)
            self.assertEqual(calls,["mathlib","formal_conjectures","crossref","openai_math"])
            self.assertEqual(result["results"][-1]["http_status"],403)
            self.assertNotIn("https://",str(result))
        finally:
            c.close()
