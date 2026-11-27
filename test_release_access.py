import unittest
from unittest.mock import patch
from app import app
class ReleaseAccess(unittest.TestCase):
    def test_private_routes_require_credentials(self):
        with patch.dict("os.environ",{"SUBMISSION_KEY":"test-operator"}):
            c=app.test_client()
            for path in ("/api/reviewers/operator/health","/api/reviewers/operator/audit","/api/reviewers/applications","/api/reviewers/submissions","/api/operator/discovery-alerts"):
                self.assertEqual(c.get(path).status_code,403,path)
            self.assertEqual(c.post("/api/reviewers/operator/missions/unknown/requeue",json={}).status_code,403)
    def test_account_mobile_markup(self):
        r=app.test_client().get("/account")
        self.assertEqual(r.status_code,200)
        self.assertIn(b'width=device-width',r.data)
        self.assertIn(b'telegram_alerts',r.data)
