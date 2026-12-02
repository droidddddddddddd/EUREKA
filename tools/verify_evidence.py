#!/usr/bin/env python3
"""Verify a saved EUREKA evidence package offline.

Usage: python tools/verify_evidence.py package.json --fingerprint <sha256 hex of the public key from /api/evidence-key>
Recomputes package_sha256, checks the Ed25519 signature, and checks the signing key matches the
fingerprint you obtained independently. Requires: pip install cryptography.
"""
import argparse, base64, hashlib, json, sys

SCHEME = "eureka-evidence-signature-v1"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("package")
    ap.add_argument("--fingerprint", required=True)
    a = ap.parse_args()
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    pkg = json.load(open(a.package))
    sig = pkg.get("signature") or {}
    body = {k: v for k, v in pkg.items() if k not in ("package_sha256", "signature")}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    pub = base64.b64decode(sig.get("public_key_base64", ""))
    ok_hash = digest == pkg.get("package_sha256") == sig.get("package_sha256")
    ok_key = hashlib.sha256(pub).hexdigest() == a.fingerprint.strip().lower()
    stmt = json.dumps({"scheme": SCHEME, "mission": str(pkg["mission"]["id"]), "package_sha256": digest,
                       "signed_at": str(sig.get("signed_at"))}, sort_keys=True, separators=(",", ":")).encode()
    try:
        Ed25519PublicKey.from_public_bytes(pub).verify(base64.b64decode(sig.get("signature_base64", "")), stmt)
        ok_sig = True
    except (InvalidSignature, ValueError):
        ok_sig = False
    print(json.dumps({"hash_matches": ok_hash, "key_fingerprint_matches": ok_key, "signature_valid": ok_sig,
                      "valid": ok_hash and ok_key and ok_sig, "package_sha256": digest}, indent=2))
    print("A valid signature proves origin and integrity only, not scientific correctness.", file=sys.stderr)
    return 0 if ok_hash and ok_key and ok_sig else 1


if __name__ == "__main__":
    sys.exit(main())
