import unittest
from research_followups import catalog_proposals
class CatalogFollowups(unittest.TestCase):
    def test_bounded(self):
        r={"experiment":"Published exoplanet catalog screening","flags":[{"planet":"Example "+str(i),"parameter":"pl_rade","robust_z":4+i} for i in range(5)]}
        q=catalog_proposals("Astronomy catalog screening: test",r)
        self.assertEqual(len(q),3)
        self.assertIn("Example 4",q[0])
        self.assertEqual(catalog_proposals("Other",r),[])
