import os,unittest
from unittest.mock import patch
from flask import Flask
from reviewer_api import api,editorial_write_allowed
class EditorialSecurity(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.register_blueprint(api)
    def test_operator_routes_reject_unauthorized(self):
        with patch.dict(os.environ,{"SUBMISSION_KEY":"synthetic-operator-secret"}),patch("reviewer_api.db",side_effect=AssertionError("Unauthorized request reached database")):
            client=self.app.test_client()
            for path in ("operator/publications/m/c/authorize","operator/publications/p/withdraw","operator/publications/p/screen","operator/publications/p/full-release"):
                for headers in ({},{"Authorization":"Bearer invalid"}):
                    self.assertEqual(client.post("/api/reviewers/"+path,json={},headers=headers).status_code,403)
    def test_browser_write_guard(self):
        for origin,custom,expected in (("https://eureka-labs.onrender.com","1",True),("https://example.org","1",False),("https://eureka-labs.onrender.com","0",False)):
            with self.app.test_request_context("/",method="POST",json={},headers={"Origin":origin,"X-Eureka-Editorial":custom,"Cookie":"eureka_session=synthetic"}):
                self.assertEqual(editorial_write_allowed(),expected)
        with self.app.test_request_context("/",method="POST",json={}):
            self.assertFalse(editorial_write_allowed())
