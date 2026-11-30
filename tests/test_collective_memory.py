import json
import sqlite3
import tempfile
import pathlib
import unittest
from collective_memory import retrieve

class MemoryTests(unittest.TestCase):
    def test_reconnect_and_screening(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "memory.db"
            with sqlite3.connect(path) as c:
                c.executescript("""
                CREATE TABLE contributions(id TEXT PRIMARY KEY, mission TEXT, body TEXT, created INTEGER);
                CREATE TABLE contribution_reviews(id TEXT PRIMARY KEY, contribution TEXT, decision TEXT, created INTEGER);
                """)
                body = json.dumps({"hypothesis":"fixture", "method":"bounded test", "evidence":"observed", "limitations":"synthetic"})
                c.executemany("INSERT INTO contributions VALUES(?,?,?,?)", [
                    ("accepted","m",body,1), ("pending","m",body,2),
                    ("revised","m",body,3), ("other","n",body,4),
                    ("malformed","m","invalid json",5)])
                c.executemany("INSERT INTO contribution_reviews VALUES(?,?,?,?)", [
                    ("r1","accepted","accepted_for_research",1),
                    ("r2","revised","accepted_for_research",1),
                    ("r3","revised","needs_revision",2),
                    ("r4","other","accepted_for_research",1),
                    ("r5","malformed","accepted_for_research",1)])
                before = retrieve(c,"m")
            c.close()
            with sqlite3.connect(path) as c:
                after = retrieve(c,"m")
                self.assertEqual(before,after)
                self.assertEqual([r["contribution"] for r in after["records"]],["accepted"])
                self.assertFalse(after["records"][0]["scientifically_verified"])
                self.assertEqual(after["records"][0]["summary"]["evidence"],"observed")
                self.assertEqual(retrieve(c,"missing")["records"],[])
            c.close()

if __name__ == "__main__":
    unittest.main()
