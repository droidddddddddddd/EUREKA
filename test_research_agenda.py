import unittest,sqlite3
from research_agenda import seed, AGENDA, DIVISIONS, CRYPTO_TRACKS, FLAGSHIP_CRYPTO
class AgendaTests(unittest.TestCase):
    def test_bounded_and_idempotent(self):
        c=sqlite3.connect(":memory:")
        c.execute("CREATE TABLE missions(question TEXT UNIQUE,status TEXT)")
        def submit(q):c.execute("INSERT INTO missions VALUES(?,'queued')",(q,))
        seed(lambda:c,submit)
        first={q[0] for q in c.execute("SELECT question FROM missions")}
        seed(lambda:c,submit)
        self.assertEqual(first,{q[0] for q in c.execute("SELECT question FROM missions")})
        expected={FLAGSHIP_CRYPTO}
        expected.update("RSA-2048 cryptographic resilience: "+code+" — "+objective for code,objective in CRYPTO_TRACKS)
        expected.update(n+": "+q for n,q in AGENDA[:2])
        expected.update(n+": "+q for n,q in DIVISIONS)
        self.assertEqual(first,expected)
        self.assertEqual(len(first),12)
