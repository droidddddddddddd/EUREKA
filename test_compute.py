import unittest,tempfile,os
import engine,compute
class ComputeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=engine.DB
        engine.DB=os.path.join(self.tmp.name,"test.db")
    def tearDown(self):
        engine.DB=self.old
        self.tmp.cleanup()
    def test_lifecycle(self):
        self.assertTrue(compute.grant("a","g",100))
        self.assertFalse(compute.grant("a","g",100))
        self.assertTrue(compute.reserve("a","j",80))
        self.assertFalse(compute.reserve("a","j",80))
        self.assertEqual(compute.balance("a"),20)
        with self.assertRaises(ValueError):compute.reserve("a","j2",21)
        with self.assertRaises(ValueError):compute.settle("b","j",20)
        with self.assertRaises(ValueError):compute.settle("a","j",81)
        self.assertTrue(compute.settle("a","j",30))
        self.assertFalse(compute.settle("a","j",30))
        self.assertEqual(compute.balance("a"),70)
        self.assertEqual(compute.balance("b"),0)
