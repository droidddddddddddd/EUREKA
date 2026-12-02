import base64, copy, os, sqlite3, tempfile, unittest
from unittest.mock import patch
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
import evidence_signing


def fresh_seed():
    k = Ed25519PrivateKey.generate()
    return base64.b64encode(k.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                            serialization.NoEncryption())).decode()


class EvidenceSigning(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        path = self.tmp.name + "/t.db"

        def connect():
            c = sqlite3.connect(path)
            c.row_factory = sqlite3.Row
            c.execute("CREATE TABLE IF NOT EXISTS missions(id TEXT PRIMARY KEY,question TEXT UNIQUE,status TEXT,parent TEXT)")
            c.execute("CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, mission TEXT, role TEXT, body TEXT, created TEXT)")
            return c
        import app as module
        self.seed = fresh_seed()
        self.env = patch.dict(os.environ, {evidence_signing.ENV: self.seed})
        self.patches = [patch.object(module, "connect", connect), self.env]
        for p in self.patches:
            p.start()
        self.client = module.app.test_client()
        with connect() as c:
            c.execute("INSERT INTO missions VALUES('m1','Prime gaps between consecutive primes','queued',NULL)")
            c.execute("INSERT INTO events(mission,role,body,created) VALUES('m1','Research','note','2026-12-02')")

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_signed_package_verifies_and_never_exposes_private_key(self):
        r = self.client.get("/api/evidence/m1")
        self.assertEqual(r.status_code, 200)
        pkg = r.json
        s = pkg["signature"]
        self.assertEqual(s["status"], "signed")
        self.assertEqual(s["algorithm"], "Ed25519")
        self.assertEqual(s["package_sha256"], pkg["package_sha256"])
        key = self.client.get("/api/evidence-key").json
        self.assertTrue(key["configured"])
        self.assertEqual(key["key_id"], s["key_id"])
        self.assertEqual(len(key["fingerprint_sha256"]), 64)
        for body in (r.data, self.client.get("/api/evidence-key").data, self.client.get("/api/evidence/m1/verify").data):
            self.assertNotIn(self.seed.encode(), body)
        v = self.client.post("/api/evidence-verify", json=pkg).json
        self.assertTrue(v["valid"], v)
        self.assertTrue(self.client.get("/api/evidence/m1/verify").json["valid"])
        self.assertEqual(self.client.get("/api/evidence/nope/verify").status_code, 404)

    def test_tampering_is_detected(self):
        pkg = self.client.get("/api/evidence/m1").json
        bad = copy.deepcopy(pkg)
        bad["events"][0]["body"] = "edited"
        v = self.client.post("/api/evidence-verify", json=bad).json
        self.assertFalse(v["valid"])
        self.assertFalse(v["hash_matches"])
        bad = copy.deepcopy(pkg)
        bad["signature"]["signed_at"] = "2000-01-01T00:00:00Z"
        self.assertFalse(self.client.post("/api/evidence-verify", json=bad).json["signature_valid"])
        bad = copy.deepcopy(pkg)
        other = Ed25519PrivateKey.generate()
        raw = other.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        bad["signature"]["public_key_base64"] = base64.b64encode(raw).decode()
        bad["signature"]["signature_base64"] = base64.b64encode(other.sign(evidence_signing.statement(
            "m1", pkg["package_sha256"], pkg["signature"]["signed_at"]))).decode()
        v = self.client.post("/api/evidence-verify", json=bad).json
        self.assertTrue(v["signature_valid"])
        self.assertFalse(v["trusted_key"])
        self.assertFalse(v["valid"])
        self.assertEqual(self.client.post("/api/evidence-verify", data="x").status_code, 400)

    def test_offline_verifier(self):
        import json, subprocess, sys
        pkg = self.client.get("/api/evidence/m1").json
        fp = self.client.get("/api/evidence-key").json["fingerprint_sha256"]
        f = self.tmp.name + "/p.json"
        json.dump(pkg, open(f, "w"))
        tool = os.path.join(os.path.dirname(__file__), "..", "tools", "verify_evidence.py")
        self.assertEqual(subprocess.run([sys.executable, tool, f, "--fingerprint", fp], capture_output=True).returncode, 0)
        self.assertEqual(subprocess.run([sys.executable, tool, f, "--fingerprint", "0" * 64], capture_output=True).returncode, 1)

    def test_unsigned_when_not_configured(self):
        with patch.dict(os.environ, {evidence_signing.ENV: ""}):
            pkg = self.client.get("/api/evidence/m1").json
            self.assertEqual(pkg["signature"]["status"], "unsigned")
            self.assertFalse(self.client.get("/api/evidence-key").json["configured"])
            self.assertFalse(self.client.get("/api/evidence/m1/verify").json["valid"])
        with patch.dict(os.environ, {evidence_signing.ENV: "not-base64!"}):
            self.assertEqual(self.client.get("/api/evidence/m1").json["signature"]["status"], "unsigned")


if __name__ == "__main__":
    unittest.main()
