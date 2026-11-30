"""Reuse EUREKA's shared inference budget and zero-price routing."""
import os

def available(env=None,ask=None):
    env=os.environ if env is None else env
    if env.get("KEPLER_FREE_REASONING_ENABLED")!="true" or not env.get("OPENROUTER_API_KEY"):
        return []
    from engine import FREE_MODELS
    if FREE_MODELS.get("openrouter")!="openrouter/free":
        return []
    if ask is None:
        from engine import ask
    def generate(prompt):
        if len(prompt)>24000:raise ValueError("Prompt exceeds engine limit")
        return ask("Kepler mathematical researcher",prompt,"openrouter")
    return [("openrouter/free",True,generate)]
