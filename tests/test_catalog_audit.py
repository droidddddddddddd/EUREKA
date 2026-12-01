import sqlite3
import unittest
from contextlib import contextmanager
from catalog_audit import audit, audit_queue, read_audit

class CatalogAuditTests(unittest.TestCase):
    def test_queue_and_persistence(self):
        c=sqlite3.connect(":memory:")
        self.addCleanup(c.close)
        c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY,question TEXT,status TEXT,parent TEXT)")
        c.executemany("INSERT INTO missions VALUES(?,?,?,?)",[
            ("a","Public question A","queued",None),
            ("b","Public question B","running",None),
            ("c","Child question","queued","a")])
        @contextmanager
        def connector():
            with c:
                yield c
        now=1000000
        self.assertEqual([r["mission"] for r in audit_queue(c,now)],["a","b"])
        report=audit("a","Public question A",connector,lookup=lambda q:{"literature_leads":[{"title":"Possible lead"}]},clock=lambda:now)
        self.assertEqual(report["status"],"review_required")
        self.assertFalse(report["scientifically_verified"])
        self.assertEqual(read_audit(c,"a"),report)
        self.assertEqual([r["mission"] for r in audit_queue(c,now)],["b"])
        self.assertEqual(c.execute("SELECT status FROM missions WHERE id='a'").fetchone()[0],"queued")
        self.assertEqual(len(audit_queue(c,now+8*86400)),2)
