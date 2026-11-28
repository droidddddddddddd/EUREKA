import sqlite3,unittest
from unittest.mock import patch
from formal_catalog import import_manifest,mission_target

class FormalCatalogTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY,question TEXT UNIQUE,status TEXT,parent TEXT)")
        self.c.commit()
        self.row=dict(repository="https://github.com/google-deepmind/formal-conjectures",revision="a"*40,path="Example.lean",theorem="fixture",question="Synthetic test question only",license="Apache-2.0",attribution="Synthetic fixture",toolchain="fixture",target="True")
    def tearDown(self):
        self.c.close()
    def test_dry_run(self):
        with patch("formal_catalog.connect",side_effect=AssertionError("Unexpected database access")):
            self.assertEqual(len(import_manifest([self.row])),1)
    def test_import_and_immutability(self):
        with patch("formal_catalog.connect",return_value=self.c):
            result=import_manifest([self.row],True)[0]
            self.assertEqual(import_manifest([self.row],True)[0],result)
            target=mission_target(self.c,result["id"])
            self.assertEqual(target["source"],self.row)
            self.assertFalse(target["formal_proof_verified"])
            self.assertFalse(target["novelty_verified"])
            self.assertEqual(self.c.execute("SELECT count(*) FROM missions").fetchone()[0],1)
            with self.assertRaises(ValueError):
                import_manifest([{**self.row,"target":"False"}],True)
    def test_invalid_manifest(self):
        for changes in ({"revision":"main"},{"path":"../bad.lean"},{"license":"unknown"},{"repository":"https://example.invalid"}):
            with self.assertRaises(ValueError):import_manifest([{**self.row,**changes}])
        with self.assertRaises(ValueError):import_manifest([self.row]*26)
