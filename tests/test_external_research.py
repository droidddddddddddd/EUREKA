import unittest
from external_research import catalogue, search

class ExternalResearchTests(unittest.TestCase):
    def test_catalogue_complete(self):
        data=catalogue()
        families=data["families"]
        self.assertEqual(len(families),375)
        self.assertEqual(len({f["family"] for f in families}),375)
        self.assertEqual(sum(len(f["manuscripts"]) for f in families),730)
        self.assertTrue(all(f["manuscripts"] for f in families))
        self.assertEqual(data["verification"],"external_unverified")

    def test_search(self):
        result=search("tensor geometry",5)
        self.assertTrue(result["results"])
        self.assertLessEqual(len(result["results"]),5)
        self.assertFalse(result["scientifically_verified"])
        self.assertEqual(result["verification"],"external_unverified")
        self.assertEqual(result["source"],"https://github.com/openai/math")
        self.assertEqual(search("zzzxqnonexistent")["results"],[])

    def test_bounds(self):
        for query in (""," ","!!!","x"*201):
            with self.assertRaises(ValueError):
                search(query)
        for limit in (0,31,True):
            with self.assertRaises(ValueError):
                search("geometry",limit)
