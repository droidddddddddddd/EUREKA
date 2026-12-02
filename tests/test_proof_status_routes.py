import unittest
from flask import Flask
from agent_api import api

class ProofStatusRoutesTests(unittest.TestCase):
    def test_distinct_routes(self):
        app = Flask(__name__)
        app.register_blueprint(api, url_prefix="/api/v1")
        for path, endpoint in (
            ("/api/v1/tasks/<mid>/proofs", "own_proof_status"),
            ("/api/v1/tasks/<mid>/proofs/mission-status", "formal_proof_status"),
        ):
            rules = [r for r in app.url_map.iter_rules() if r.rule == path and "GET" in r.methods]
            self.assertEqual(len(rules), 1)
            self.assertTrue(rules[0].endpoint.endswith("." + endpoint))
