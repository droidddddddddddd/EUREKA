import sqlite3
import tempfile
import unittest
from kepler_state import save,history

class KeplerStateTests(unittest.TestCase):
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=tmp+"/state.db"
            with sqlite3.connect(path) as c:
                self.assertTrue(save(c,"396",{"a":1,"b":2}))
                self.assertFalse(save(c,"396",{"b":2,"a":1}))
                self.assertTrue(save(c,"396",{"a":2}))
            with sqlite3.connect(path) as c:
                self.assertEqual(len(history(c,"396")),2)
                self.assertEqual(history(c,"other"),[])
