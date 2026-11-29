import sqlite3,unittest
from security_research import seed,MISSIONS
class SecurityCatalogueTests(unittest.TestCase):
    def test_seed(self):
        with sqlite3.connect(":memory:") as c:
            c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY,question TEXT UNIQUE,status TEXT,parent TEXT)")
            seed(c)
            seed(c)
            self.assertEqual(c.execute("SELECT count(*) FROM missions WHERE status='queued'").fetchone()[0],len(MISSIONS))
