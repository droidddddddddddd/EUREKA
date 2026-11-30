import unittest
from tools.external_inventory_audit import compare

class ExternalInventoryAuditTests(unittest.TestCase):
    def test_detect_changes(self):
        local = {"same": {"git_blob": "a"}, "old": {"git_blob": "b"}, "edited": {"git_blob": "c"}}
        remote = {"same": {"git_blob": "a"}, "new": {"git_blob": "d"}, "edited": {"git_blob": "e"}}
        self.assertEqual(compare(local, remote), {"added": ["new"], "removed": ["old"], "changed": ["edited"]})

    def test_unchanged(self):
        rows = {"proofs/example.lean": {"git_blob": "a"}}
        self.assertEqual(compare(rows, rows), {"added": [], "removed": [], "changed": []})

if __name__ == "__main__":
    unittest.main()
