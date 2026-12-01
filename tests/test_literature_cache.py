import unittest
import sqlite3
import tempfile
from pathlib import Path
from contextlib import contextmanager
from literature_discovery import discover_cached, CACHE_TTL

class CacheTests(unittest.TestCase):
    def test_reuse_expiry_and_isolation(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"cache.db"
            @contextmanager
            def connector():
                c=sqlite3.connect(path)
                try:
                    with c:
                        yield c
                finally:
                    c.close()
            calls=[]
            now=[100]
            def fetch(q,n):
                calls.append((q,n))
                return {"literature_leads":[{"title":"original"}]}
            def lookup():
                return discover_cached("Public mathematical question",fetch=fetch,clock=lambda:now[0],connector=connector)
            lookup()["literature_leads"][0]["title"]="changed"
            self.assertEqual(lookup()["literature_leads"][0]["title"],"original")
            self.assertEqual(len(calls),1)
            now[0]+=CACHE_TTL
            lookup()
            self.assertEqual(len(calls),2)
