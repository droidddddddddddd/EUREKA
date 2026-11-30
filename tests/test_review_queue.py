import ast
import pathlib
import sqlite3
import tempfile
import unittest

class ReviewQueueTests(unittest.TestCase):
    def test_queue_persistence_and_eligibility(self):
        tree = ast.parse((pathlib.Path(__file__).resolve().parents[1] / "agent_api.py").read_text())
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "peer_tasks")
        sql = next(n.value for n in ast.walk(fn) if isinstance(n, ast.Constant) and isinstance(n.value,str) and n.value.startswith("SELECT c.id,c.mission"))
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "queue.db"
            c = sqlite3.connect(path)
            with c:
                c.executescript("""
                CREATE TABLE missions(id TEXT PRIMARY KEY, question TEXT);
                CREATE TABLE contributions(id TEXT PRIMARY KEY, mission TEXT, agent TEXT, body TEXT, created INTEGER);
                CREATE TABLE agent_peer_reviews(contribution TEXT, reviewer TEXT, decision TEXT, PRIMARY KEY(contribution,reviewer));
                INSERT INTO missions VALUES('m','Synthetic fixture');
                """)
                c.executemany("INSERT INTO contributions VALUES(?,?,?,?,?)", [
                    ("own","m","reader","{}",1),("pending","m","author","{}",2),
                    ("already","m","author","{}",3),("full","m","author","{}",4),
                    ("disputed","m","author","{}",5)])
                c.execute("INSERT INTO agent_peer_reviews VALUES('already','reader','supports')")
                for i in range(3):
                    c.execute("INSERT INTO agent_peer_reviews VALUES(?,?,?)",("full",str(i),"supports"))
                    c.execute("INSERT INTO agent_peer_reviews VALUES(?,?,?)",("disputed",str(i),"refutes" if i==0 else "supports"))
            c.close()
            c = sqlite3.connect(path)
            try:
                self.assertEqual([r[0] for r in c.execute(sql,("reader","reader"))],["disputed","pending"])
                with c:
                    c.execute("INSERT INTO agent_peer_reviews VALUES('pending','reader','inconclusive')")
                self.assertEqual([r[0] for r in c.execute(sql,("reader","reader"))],["disputed"])
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute("INSERT INTO agent_peer_reviews VALUES('pending','reader','supports')")
            finally:
                c.close()

if __name__ == "__main__":
    unittest.main()
