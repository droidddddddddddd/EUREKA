import math
import unittest
from kepler_erdos396 import check,search

class Erdos396Tests(unittest.TestCase):
    def test_exact(self):
        for n in range(1,101):
            for k in range(min(n,10)):
                self.assertEqual(check(n,k),math.comb(2*n,n)%math.prod(range(n-k,n+1))==0)
    def test_bounds(self):
        self.assertEqual(search(0,1,10)["witness"],1)
        self.assertFalse(search(2,3,100)["universal_proof"])
        with self.assertRaises(ValueError):search(1,1,10000)
