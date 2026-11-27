import unittest
from scientific_catalog import screen
class CatalogScreen(unittest.TestCase):
    def test_outlier(self):
        rows=[{"pl_name":str(i),"pl_orbper":1+i/20,"pl_rade":1+i/20} for i in range(25)]
        rows[-1]["pl_orbper"]=100000
        r=screen({"rows":rows})
        self.assertTrue(any(x["planet"]=="24" for x in r["flags"]))
        self.assertFalse(r["novelty_verified"])
    def test_small(self):
        self.assertEqual(screen({"rows":[]})["flags"],[])
