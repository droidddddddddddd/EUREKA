import unittest
from unittest.mock import patch
from flask import Flask
from google_login import initialize
class GoogleStartupTests(unittest.TestCase):
    def test_session_initialized_before_request(self):
        app=Flask(__name__)
        with patch.dict("os.environ",{"ACCOUNT_SESSION_SECRET":"test-only-secret"}):initialize(app)
        self.assertEqual(app.secret_key,"test-only-secret")
        self.assertTrue(app.config["SESSION_COOKIE_SECURE"])
        self.assertTrue(app.config["SESSION_COOKIE_HTTPONLY"])
