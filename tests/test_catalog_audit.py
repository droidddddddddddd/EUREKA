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

    def test_agent_review_sync(self):
        from catalog_audit import sync_agent_reviews
        c=sqlite3.connect(":memory:")
        self.addCleanup(c.close)
        c.executescript("""
        CREATE TABLE missions(id TEXT PRIMARY KEY,question TEXT,status TEXT,parent TEXT);
        CREATE TABLE contributions(id TEXT,mission TEXT,created INTEGER);
        CREATE TABLE contribution_reviews(id TEXT,contribution TEXT,decision TEXT,created INTEGER);
        INSERT INTO missions VALUES('root','Question','queued',NULL);
        INSERT INTO missions VALUES('child','Catalog literature audit: test','queued','root');
        INSERT INTO contributions VALUES('a','child',100);
        INSERT INTO contribution_reviews VALUES('r','a','rejected',101);
        """)
        self.assertEqual(sync_agent_reviews(c),0)
        self.assertEqual(read_audit(c,'root')['status'],'not_audited')
        c.execute("INSERT INTO contribution_reviews VALUES('s','a','accepted_for_research',102)")
        self.assertEqual(sync_agent_reviews(c),1)
        self.assertEqual(sync_agent_reviews(c),0)
        report=read_audit(c,'root')
        self.assertEqual(report['contribution'],'a')
        self.assertFalse(report['scientifically_verified'])
        self.assertEqual(c.execute("SELECT status FROM missions WHERE id='root'").fetchone()[0],'queued')
