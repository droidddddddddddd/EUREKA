import sqlite3
import unittest
from radar_scout import parse_feed, run, priority

FEED=b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>https://arxiv.org/abs/2611.12345v1</id><title>Formal verification</title><summary>Complexity theory research</summary></entry><entry><id>https://example.org/abs/2611.12346</id><title>Invalid source</title><summary>Ignore</summary></entry></feed>'''

class ScoutTests(unittest.TestCase):
    def test_feed_and_deduplication(self):
        with sqlite3.connect(":memory:") as c:
            first=run(c,FEED)
            self.assertEqual(len(first),1)
            self.assertEqual(first,run(c,FEED))
            self.assertFalse(first[0]["mission_created"])
            self.assertFalse(first[0]["source_verified"])
            self.assertEqual(c.execute("SELECT COUNT(*) FROM radar_candidates").fetchone()[0],1)
    def test_unsafe_xml(self):
        with self.assertRaises(ValueError):
            list(parse_feed(b'<!DOCTYPE feed><feed/>'))
    def test_priority_is_not_verification(self):
        p=priority("Formal verification","Complexity theory")
        self.assertEqual(p["review_priority"],2)
        self.assertFalse(p["scientific_significance_verified"])
