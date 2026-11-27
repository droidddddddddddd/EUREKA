import unittest,json
from scientific_catalog import parse
class CatalogTests(unittest.TestCase):
    def test_valid(self):
        raw=json.dumps([{"pl_name":"Example b","hostname":"Example","pl_orbper":2.5,"pl_rade":1.2}]).encode()
        self.assertEqual(parse(raw)["row_count"],1)
    def test_invalid(self):
        with self.assertRaises(ValueError):parse(b'[]')
