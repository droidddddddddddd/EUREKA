import unittest
from kepler_providers import available

class ProviderTests(unittest.TestCase):
    def test_opt_in(self):
        self.assertEqual(available({"OPENROUTER_API_KEY":"fixture"}),[])
        self.assertEqual(available({"KEPLER_FREE_REASONING_ENABLED":"true","OPENAI_API_KEY":"fixture"}),[])
        calls=[]
        def ask(*args):
            calls.append(args)
            return "fixture"
        providers=available({"KEPLER_FREE_REASONING_ENABLED":"true","OPENROUTER_API_KEY":"fixture"},ask)
        self.assertEqual(len(providers),1)
        self.assertTrue(providers[0][1])
        self.assertEqual(providers[0][2]("research"),"fixture")
        self.assertEqual(calls[0][2],"openrouter")
