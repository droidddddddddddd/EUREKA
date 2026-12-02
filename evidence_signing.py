"""W6.2 evidence package signing (Ed25519).

The private key is read only from the EUREKA_EVIDENCE_SIGNING_KEY environment variable
(base64 of the 32-byte Ed25519 seed). It is never logged, returned, or written anywhere.
The signature covers a canonical statement binding the mission id, the package SHA-256
and the signing time. A signature proves the package came from this server unchanged;
it says nothing about scientific correctness.
"""
import base64, datetime, hashlib, json, os

ENV = "EUREKA_EVIDENCE_SIGNING_KEY"
SCHEME = "eureka-evidence-signature-v1"
ALGORITHM = "Ed25519"
NOTICE = ("A valid signature proves this package was produced by the EUREKA server and has not been changed since. "
          "It does not establish that any claim in it is correct, novel, or formally proven.")


def _b64(b):
    return base64.b64encode(b).decode()


def _private():
    raw = os.environ.get(ENV, "").strip()
    if not raw:
        return None
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        seed = base64.b64decode(raw, validate=True)
        if len(seed) != 32:
            return None
        return Ed25519PrivateKey.from_private_bytes(seed)
    except Exception:  # never include key material in errors
        return None


def _pub_raw(pub):
    from cryptography.hazmat.primitives import serialization
    return pub.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def key_id_for(pub_raw):
    return "ed25519:" + hashlib.sha256(pub_raw).hexdigest()[:16]


def public_key():
    k = _private()
    if k is None:
        return {"configured": False, "algorithm": ALGORITHM, "scheme": SCHEME,
                "status": "signing_not_configured", "notice": NOTICE}
    raw = _pub_raw(k.public_key())
    return {"configured": True, "algorithm": ALGORITHM, "scheme": SCHEME,
            "key_id": key_id_for(raw), "public_key_base64": _b64(raw),
            "fingerprint_sha256": hashlib.sha256(raw).hexdigest(),
            "statement_format": 'canonical JSON {"scheme","mission","package_sha256","signed_at"} (sorted keys, no spaces), UTF-8',
            "notice": NOTICE}


def statement(mission, package_sha256, signed_at):
    return json.dumps({"scheme": SCHEME, "mission": mission, "package_sha256": package_sha256, "signed_at": signed_at},
                      sort_keys=True, separators=(",", ":")).encode()


def package_hash(package):
    body = {k: v for k, v in package.items() if k not in ("package_sha256", "signature")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def sign(package):
    """Return a signature block for a built package (package_sha256 already set)."""
    k = _private()
    if k is None:
        return {"status": "unsigned", "reason": "Signing key is not configured on this server.", "notice": NOTICE}
    signed_at = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    mission = str(package["mission"]["id"])
    sig = k.sign(statement(mission, package["package_sha256"], signed_at))
    raw = _pub_raw(k.public_key())
    return {"status": "signed", "algorithm": ALGORITHM, "scheme": SCHEME, "key_id": key_id_for(raw),
            "public_key_base64": _b64(raw), "mission": mission, "package_sha256": package["package_sha256"],
            "signed_at": signed_at, "signature_base64": _b64(sig), "notice": NOTICE}


def verify(package, public_key_b64=None):
    """Verify a signed package offline-style: recompute the hash, then check the Ed25519 signature."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    out = {"hash_matches": False, "signature_valid": False, "trusted_key": False}
    if not isinstance(package, dict) or not isinstance(package.get("signature"), dict) or not isinstance(package.get("mission"), dict):
        out["error"] = "Package with mission and signature block required"
        return out
    s = package["signature"]
    recomputed = package_hash(package)
    out["package_sha256"] = recomputed
    out["hash_matches"] = recomputed == package.get("package_sha256") == s.get("package_sha256")
    try:
        pub_raw = base64.b64decode(public_key_b64 or s.get("public_key_base64", ""), validate=True)
        sig = base64.b64decode(s.get("signature_base64", ""), validate=True)
        Ed25519PublicKey.from_public_bytes(pub_raw).verify(
            sig, statement(str(package["mission"].get("id")), recomputed, str(s.get("signed_at"))))
        out["signature_valid"] = str(s.get("mission")) == str(package["mission"].get("id"))
        out["key_id"] = key_id_for(pub_raw)
    except (InvalidSignature, ValueError, TypeError):
        out["signature_valid"] = False
    current = public_key()
    out["trusted_key"] = bool(current.get("configured") and out.get("key_id") == current.get("key_id"))
    out["valid"] = out["hash_matches"] and out["signature_valid"] and out["trusted_key"]
    out["notice"] = NOTICE
    return out
