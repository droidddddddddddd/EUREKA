import unittest

class RouteIntegrityTests(unittest.TestCase):
    def test_no_duplicate_research_routes(self):
        from app import app
        seen = {}
        for rule in app.url_map.iter_rules():
            if not (rule.rule.startswith("/api/open/") or rule.rule.startswith("/publications") or rule.rule == "/research/reports"):
                continue
            for method in rule.methods - {"HEAD", "OPTIONS"}:
                key = (rule.rule, method)
                self.assertNotIn(key, seen, f"Duplicate route {key}: {seen.get(key)} and {rule.endpoint}")
                seen[key] = rule.endpoint
        self.assertEqual(seen[("/publications", "GET")], "scientific_publication_archive")
        self.assertEqual(seen[("/research/reports", "GET")], "library")
        for method in ("GET", "POST"):
            self.assertTrue(seen[("/api/open/compute-experiment-plans/<mid>", method)].endswith(".mission_experiments"))
        self.assertTrue(seen[("/api/open/experiments/<mid>", "GET")].endswith(".experiment_list"))
        self.assertTrue(seen[("/api/open/experiments/<mid>", "POST")].endswith(".experiment_submit"))
