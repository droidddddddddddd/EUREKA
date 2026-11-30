import json,unittest
from unittest.mock import patch,MagicMock
from bibliographic_checks import lookup
class BibliographicTests(unittest.TestCase):
    @patch("bibliographic_checks.requests.get")
    def test_lookup(self,get):
        r=get.return_value.__enter__.return_value
        r.status_code=200
        r.iter_content.return_value=[json.dumps({"message":{"DOI":"10.1234/example","title":["Example"]}}).encode()]
        v=lookup("doi","10.1234/example")
        self.assertEqual(v["status"],"metadata_located")
        self.assertFalse(v["claim_support_verified"])
        self.assertFalse(get.call_args.kwargs["allow_redirects"])
        r.status_code=404
        self.assertEqual(lookup("doi","10.1234/example")["status"],"not_located_by_provider")
        r.status_code=429
        self.assertEqual(lookup("doi","10.1234/example")["status"],"service_unavailable")
        with self.assertRaises(ValueError):lookup("doi","https://example.org")
        r.status_code=200
        r.iter_content.return_value=[b"x"*500001]
        self.assertEqual(lookup("doi","10.1234/example")["status"],"service_unavailable")
