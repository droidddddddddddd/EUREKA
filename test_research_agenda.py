import unittest,sqlite3
from research_agenda import seed
class AgendaTests(unittest.TestCase):
    def test_bounded_and_idempotent(self):
        c=sqlite3.connect(":memory:")
        c.execute("CREATE TABLE missions(question TEXT UNIQUE,status TEXT)")
        def submit(q):c.execute("INSERT INTO missions VALUES(?,'queued')",(q,))
        seed(lambda:c,submit);seed(lambda:c,submit)
        self.assertEqual(c.execute("SELECT count(*) FROM missions").fetchone()[0],6)
        self.assertTrue(any(q[0].startswith("Collatz") for q in c.execute("SELECT question FROM missions")))
