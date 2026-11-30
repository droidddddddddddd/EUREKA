import sqlite3,unittest
from unittest.mock import patch
from manuscript_revisions import propose,history

class RevisionTests(unittest.TestCase):
    def test_revision_history(self):
        c=sqlite3.connect(":memory:")
        base=dict(sha256="a"*64,evidence_sha256="b"*64,sections=[{"source":"candidate.finding"}])
        p=dict(parent=base["sha256"],evidence_sha256=base["evidence_sha256"],section="candidate.finding",text="Proposed wording",rationale="Clarify the bounded finding.")
        with patch("manuscript_revisions.draft",return_value=base):
            first=propose(c,"m","c","agent1",p)
            self.assertTrue(propose(c,"m","c","agent1",p)["duplicate"])
            second=propose(c,"m","c","agent2",dict(p,parent=first["id"],text="Alternative wording"))
            self.assertNotEqual(first["id"],second["id"])
            self.assertEqual(len(history(c,"m","c")),2)
            with self.assertRaises(ValueError):propose(c,"m","other","agent2",dict(p,parent=first["id"]))
            with self.assertRaises(ValueError):propose(c,"m","c","agent2",dict(p,evidence_sha256="stale"))
            self.assertFalse(second["publication_eligible"])
