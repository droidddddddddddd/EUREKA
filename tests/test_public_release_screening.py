import sqlite3,unittest
from publication_registry import schema,withdraw
from public_release_screening import approve
from public_research_library import catalog,entry
class ReleaseTests(unittest.TestCase):
    def test_screen_and_withdraw(self):
        c=sqlite3.connect(":memory:")
        self.addCleanup(c.close)
        schema(c)
        pid="a"*64
        c.execute("INSERT INTO publication_registry VALUES(?,?,?,?,?,?)",(pid,"m","c","digest",'{"private":"never expose"}',1))
        self.assertEqual(catalog(c),[])
        self.assertIsNone(entry(c,pid))
        data=dict(draft_sha256="digest",title="Synthetic research report",discipline="mathematics",summary="Synthetic test summary only",limitations="No scientific claim established",screening_rationale="Synthetic test fixture only",privacy_cleared=True,rights_cleared=True,safety_cleared=True)
        for bad in (dict(data,privacy_cleared=False),dict(data,draft_sha256="stale")):
            with self.assertRaises(ValueError):approve(c,pid,bad)
        approve(c,pid,data)
        self.assertEqual(len(catalog(c)),1)
        self.assertNotIn("private",entry(c,pid))
        self.assertFalse(entry(c,pid)["scientifically_verified"])
        with self.assertRaises(ValueError):approve(c,pid,dict(data,title="Changed synthetic report"))
        withdraw(c,pid,"Synthetic withdrawal test rationale")
        self.assertEqual(catalog(c),[])
        self.assertEqual(entry(c,pid)["status"],"withdrawn")
        self.assertNotIn("summary",entry(c,pid))
        with self.assertRaises(ValueError):approve(c,pid,data)
