import unittest,json
from compute_units import units,compute,reference_result
class ReferenceCache(unittest.TestCase):
    def test_cache(self):
        reference_result.cache_clear()
        u=units()[0]
        self.assertEqual(json.loads(reference_result(u["id"])),compute(u))
        reference_result(u["id"])
        self.assertEqual(reference_result.cache_info().hits,1)
