"""Security primitives for the connector authorization flow."""
import base64
import hashlib
import hmac
import re
from urllib.parse import urlsplit

def pkce_challenge(verifier):
    if not isinstance(verifier,str) or not re.fullmatch(r"[A-Za-z0-9._~-]{43,128}",verifier):
        raise ValueError("Invalid PKCE verifier")
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")

def verify_pkce(verifier,challenge):
    if not isinstance(challenge,str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",challenge):
        return False
    try:
        return hmac.compare_digest(pkce_challenge(verifier),challenge)
    except ValueError:
        return False

def allowed_redirect(uri,registered):
    if not isinstance(uri,str) or uri not in registered or len(uri)>2048:
        return False
    try:
        p=urlsplit(uri)
        return p.scheme=="https" and bool(p.hostname) and not p.username and not p.password and not p.fragment
    except ValueError:
        return False
