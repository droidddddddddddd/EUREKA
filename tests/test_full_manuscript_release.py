import sqlite3,unittest
from publication_registry import schema,withdraw
from public_release_screening import approve as screen
from full_manuscript_release import approve,public_copy
class FullReleaseTests(unittest.TestCase):
    def test_release_lifecycle(self):
        c=sqlite3.connect(":memory:")
        self.addCleanup(c.close)
        schema(c)
        pid="a"*64
        c.execute("INSERT INTO publication_registry VALUES(?,?,?,?,?,?)",(pid,"m","c","b"*64,'{"private":"PRIVATE_SENTINEL"}',1))
        self.assertIsNone(public_copy(c,pid))
        s=screen(c,pid,dict(draft_sha256="b"*64,title="Synthetic research report",discipline="mathematics",summary="Synthetic test summary only",limitations="No scientific claim established",screening_rationale="Synthetic test fixture only",privacy_cleared=True,rights_cleared=True,safety_cleared=True))
        self.assertIsNone(public_copy(c,pid))
        d=dict(summary_sha256=s["sha256"],draft_sha256=s["draft_sha256"],sections=[dict(title="Methods",content="Public synthetic content")],privacy_cleared=True,rights_cleared=True,safety_cleared=True,author_consent_attested=True,complete_copy_reviewed=True,rationale="Synthetic full release test only")
        for bad in (dict(d,author_consent_attested=False),dict(d,summary_sha256="stale"),dict(d,sections=[dict(title="Methods",content="Public",private="secret")])):
            with self.assertRaises(ValueError):approve(c,pid,bad)
        p=approve(c,pid,d)
        self.assertEqual(approve(c,pid,d),p)
        self.assertEqual(public_copy(c,pid),p)
        self.assertNotIn("PRIVATE_SENTINEL",str(p))
        self.assertNotIn("rationale",p)
        self.assertFalse(p["scientifically_verified"])
        with self.assertRaises(ValueError):approve(c,pid,dict(d,sections=[dict(title="Methods",content="Changed public copy")]))
        withdraw(c,pid,"Synthetic withdrawal test rationale")
        self.assertIsNone(public_copy(c,pid))
        with self.assertRaises(ValueError):approve(c,pid,d)
