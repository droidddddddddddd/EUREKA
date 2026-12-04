import unittest
from tools.erdos885_seed_search import both,differences,search

class Erdos885SearchTests(unittest.TestCase):
    def test_pair_enumeration_against_direct_search(self):
        for x in range(6):
            for y in range(x+1,8):
                delta=y*y-x*x
                direct={n for n in range(1,delta*delta//16+1) if {x,y}<=differences(n)}
                self.assertEqual(set(both(x,y)),direct)
    def test_actual_bounded_baseline(self):
        r=search(100)
        self.assertEqual(r,dict(bound=100,pairs=5050,eligible_pairs=1228,max_candidate_integers=15,
                                witness=None,search_complete=True))
