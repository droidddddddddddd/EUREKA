import io
import json
import unittest
from literature_discovery import discover

class LiteratureDiscoveryTests(unittest.TestCase):
    def test_deduplication_and_no_solution_claim(self):
        def opener(req, timeout):
            self.assertTrue(req.full_url.startswith("https://api.crossref.org/works?"))
            self.assertEqual(timeout, 8)
            return io.BytesIO(json.dumps({"message":{"items":[
                {"DOI":"10.1234/ABC","title":["A claimed solution"]},
                {"DOI":"10.1234/abc","title":["Duplicate"]},
                {"title":["Missing DOI"]}
            ]}}).encode())
        result = discover("Example open mathematical problem", opener=opener)
        self.assertEqual(result["scientific_status"], "not_assessed")
        self.assertEqual(len(result["literature_leads"]), 1)
        self.assertEqual(result["literature_leads"][0]["status"], "unreviewed_lead")

    def test_invalid_question(self):
        with self.assertRaises(ValueError):
            discover("short")

    def test_oversized_response(self):
        with self.assertRaises(ValueError):
            discover("Example mathematical question", opener=lambda *a, **k: io.BytesIO(b"x"*1000001))

if __name__ == "__main__":
    unittest.main()
