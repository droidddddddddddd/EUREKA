import sqlite3
import unittest
from research_session_continuity import save,recovery

class SessionContinuityTests(unittest.TestCase):
    def test_recovery(self):
        c=sqlite3.connect(":memory:")
        c.row_factory=sqlite3.Row
        try:
            self.assertIsNone(recovery(c,"a")["previous_exit"])
            save(c,"a","client_limit","Check lemma",100)
            self.assertEqual(recovery(c,"a")["previous_exit"]["next_step"],"Check lemma")
            self.assertIsNone(recovery(c,"b")["previous_exit"])
            with self.assertRaises(ValueError):save(c,"a","invented","",101)
            with self.assertRaises(ValueError):save(c,"a","other","x"*1001,101)
            save(c,"a","operator_stop","",102)
            self.assertEqual(recovery(c,"a")["previous_exit"]["reason"],"operator_stop")
        finally:c.close()
