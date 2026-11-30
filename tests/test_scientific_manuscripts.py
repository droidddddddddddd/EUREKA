import unittest
from unittest.mock import patch
from scientific_manuscripts import draft

class ManuscriptTests(unittest.TestCase):
    def test_evidence_linked_draft(self):
        p=dict(candidate=dict(finding="Reported finding",scope="Bounded",limitations="Not general"),hypothesis={"claim":"test"},experiment=None,contribution={"evidence":"reported"},challenges=[],novelty=[],replications=[],sha256="a"*64)
        with patch("scientific_manuscripts.package",return_value=p):
            a=draft(None,"mission","candidate")
            self.assertEqual(a,draft(None,"mission","candidate"))
            self.assertEqual(a["evidence_sha256"],p["sha256"])
            self.assertFalse(a["publication_eligible"])
            self.assertFalse(a["scientifically_verified"])
            self.assertIsNone(a["sections"][3]["content"])
            p["candidate"]["finding"]="Changed finding"
            self.assertNotEqual(a["sha256"],draft(None,"mission","candidate")["sha256"])
