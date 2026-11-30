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

    def test_gemini_requires_confirmation(self):
        env={"KEPLER_FREE_REASONING_ENABLED":"true","GEMINI_API_KEY":"fixture","GEMINI_FREE_MODEL":"fixture-model"}
        self.assertEqual(available(env),[])
        env["GEMINI_FREE_PROJECT_CONFIRMED"]="true"
        calls=[]
        providers=available(env,lambda *args: calls.append(args) or "fixture")
        self.assertEqual(len(providers),1)
        self.assertEqual(providers[0][2]("research"),"fixture")
        self.assertEqual(calls[0][2],"gemini")

    def test_failover(self):
        from kepler_reasoning import investigate
        import json
        env={"KEPLER_FREE_REASONING_ENABLED":"true","OPENROUTER_API_KEY":"fixture","GEMINI_API_KEY":"fixture","GEMINI_FREE_MODEL":"fixture-model","GEMINI_FREE_PROJECT_CONFIRMED":"true"}
        calls=[]
        def ask(role,prompt,provider):
            calls.append(provider)
            if provider=="openrouter":raise RuntimeError("fixture outage")
            return json.dumps({k:"Synthetic test fixture only" for k in ("hypothesis","argument","test","limitations")})
        result=investigate({}, {}, available(env,ask))
        self.assertEqual(calls,["openrouter","gemini"])
        self.assertEqual(result["status"],"candidate")
        self.assertFalse(result["scientifically_verified"])
