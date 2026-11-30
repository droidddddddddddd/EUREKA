import sqlite3,unittest,hashlib
from proof_lab import seed,catalog
from formal_catalog import mission_target
from formal_proofs import enqueue

class ProofLabTests(unittest.TestCase):
    def test_seed(self):
        with sqlite3.connect(":memory:") as c:
            c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY,question TEXT UNIQUE,status TEXT,parent TEXT)")
            seed(c)
            seed(c)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM missions").fetchone()[0],len(catalog()))
            for target in catalog():
                mid=target["mission"]
                stored=mission_target(c,mid)
                self.assertEqual(stored["target_sha256"],hashlib.sha256(target["target"].encode()).hexdigest())
                self.assertFalse(enqueue(c,mid,"fixture","by trivial")["formal_proof_verified"])
