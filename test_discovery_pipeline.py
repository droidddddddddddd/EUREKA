import unittest,sqlite3,json
from discovery_lifecycle import enrich
from discovery_alerts import inbox
from replication import initialize,counts
from peer_review import validate
class PipelineTests(unittest.TestCase):
    def test_candidate_alert_and_retraction(self):
        c=sqlite3.connect(":memory:")
        c.row_factory=sqlite3.Row
        c.execute("CREATE TABLE events(id INTEGER PRIMARY KEY,mission TEXT,role TEXT,body TEXT,created TEXT)")
        body=json.dumps(dict(potential_breakthrough=True,answer="Synthetic test claim",novelty_rationale="test only",limitations="not real"))
        c.execute("INSERT INTO events VALUES(1,'test','Discovery assessment',?,'2026-01-01')",(body,))
        alerts=inbox(c)
        self.assertEqual(len(alerts),1)
        self.assertEqual(len(inbox(c)),1)
        did=alerts[0]["discovery"]
        initialize(c)
        self.assertEqual(counts(c,did)["total"],0)
        c.execute("INSERT INTO events VALUES(2,'test','Discovery disposition',?,'2026-01-02')",(json.dumps(dict(id=did,decision="retracted",reason="synthetic")),))
        self.assertEqual(len(inbox(c)),2)
        self.assertEqual(enrich([dict(x) for x in c.execute("SELECT * FROM events ORDER BY id")])[0]["status"],"Retracted candidate")
        c.close()
    def test_peer_review(self):
        self.assertIsNone(validate({"recommendation":"verified"}))
        self.assertFalse(validate(dict(recommendation="inconclusive",reviewer="test",expertise="test",assessment="test",limitations="test",conflicts="none"))["scientifically_verified"])
