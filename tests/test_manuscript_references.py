import unittest
from unittest.mock import patch
from manuscript_references import references
class ReferenceTests(unittest.TestCase):
    def test_deduplicate_and_preserve_provenance(self):
        p=dict(sha256="a"*64,hypothesis={"prior_art":"10.1234/ABC. arXiv:2401.12345v2"},novelty={"reviews":[{"id":"r","report":{"references":"10.1234/abc"}}]})
        with patch("manuscript_references.package",return_value=p):
            r=references(None,"m","c")
            self.assertEqual(len(r["references"]),2)
            doi=next(x for x in r["references"] if x["kind"]=="doi")
            self.assertEqual(doi["sources"],["hypothesis.prior_art","novelty:r"])
            self.assertFalse(r["citation_validation_completed"])
