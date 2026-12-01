import unittest
from literature_discovery import discover_cached, _cache, _cache_lock, CACHE_TTL

class CacheTests(unittest.TestCase):
    def setUp(self):
        with _cache_lock:
            _cache.clear()
    def test_reuse_expiry_and_isolation(self):
        calls=[]
        now=[100]
        def fetch(q,n):
            calls.append((q,n))
            return {"literature_leads":[{"title":"original"}]}
        def lookup():
            return discover_cached("Public mathematical question",fetch=fetch,clock=lambda:now[0])
        lookup()["literature_leads"][0]["title"]="changed"
        self.assertEqual(lookup()["literature_leads"][0]["title"],"original")
        self.assertEqual(len(calls),1)
        now[0]+=CACHE_TTL
        lookup()
        self.assertEqual(len(calls),2)
