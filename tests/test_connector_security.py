import unittest
from connector_security import pkce_challenge,verify_pkce,allowed_redirect

class ConnectorSecurityTests(unittest.TestCase):
    def test_rfc_vector(self):
        v="dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
        c="E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"
        self.assertEqual(pkce_challenge(v),c)
        self.assertTrue(verify_pkce(v,c))
        self.assertFalse(verify_pkce("x"*43,c))
        self.assertFalse(verify_pkce("short",c))
    def test_redirect(self):
        uri="https://client.example/callback"
        self.assertTrue(allowed_redirect(uri,[uri]))
        self.assertFalse(allowed_redirect(uri+"?extra=1",[uri]))
        self.assertFalse(allowed_redirect("http://client.example/callback",["http://client.example/callback"]))
        self.assertFalse(allowed_redirect(uri+"#fragment",[uri+"#fragment"]))
