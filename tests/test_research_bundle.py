import hashlib,io,json,unittest,zipfile
from unittest.mock import patch
from research_bundle import bundle
class BundleTests(unittest.TestCase):
    def test_manifest_and_snapshot(self):
        p={"sha256":"a"*64}
        d=dict(evidence_sha256=p["sha256"],title="Draft",notice="Unverified",sections=[])
        with patch("research_bundle.package",return_value=p),patch("research_bundle.draft",return_value=d):
            raw=bundle(None,"m","c")
            self.assertEqual(raw,bundle(None,"m","c"))
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                manifest=json.loads(z.read("manifest.json"))
                self.assertFalse(manifest["scientifically_verified"])
                for name,info in manifest["files"].items():
                    body=z.read(name)
                    self.assertEqual(info["sha256"],hashlib.sha256(body).hexdigest())
                    self.assertEqual(info["bytes"],len(body))
            d["evidence_sha256"]="b"*64
            with self.assertRaises(ValueError):bundle(None,"m","c")
