"""Resident inference routes; explicit opt-in and shared daily budget."""
import os

def available(env=None,ask=None):
    env=os.environ if env is None else env
    if env.get("KEPLER_FREE_REASONING_ENABLED")!="true":
        return []
    from engine import confirmed_free_models
    if ask is None:
        from engine import ask
    def generator(provider):
        def generate(prompt):
            if len(prompt)>24000:raise ValueError("Prompt exceeds engine limit")
            return ask("Kepler mathematical researcher",prompt,provider)
        return generate
    return [(provider+"/"+model,True,generator(provider))
            for provider,model in confirmed_free_models(env).items()
            if env.get(provider.upper()+"_API_KEY")]
