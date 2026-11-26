import os,uuid,json,urllib.error
from engine import connect,ask
def run():
    results={}
    print('EUREKA_PREFLIGHT starting',flush=True)
    try:
        marker=str(uuid.uuid4())
        with connect() as c:
            c.execute("CREATE TABLE IF NOT EXISTS readiness (id TEXT PRIMARY KEY, value TEXT)")
            c.execute("INSERT INTO readiness VALUES(?,?)",(marker,"ok"))
        with connect() as c:
            assert c.execute("SELECT value FROM readiness WHERE id=?",(marker,)).fetchone()[0]=="ok"
            c.execute("DELETE FROM readiness WHERE id=?",(marker,))
        results["database"]="postgresql" if os.getenv("DATABASE_URL") else "sqlite"
    except Exception as exc:
        results["database"]=type(exc).__name__
        print("EUREKA_PREFLIGHT "+json.dumps(results),flush=True)
        return False
    print("EUREKA_PREFLIGHT database "+results["database"],flush=True)
    if results["database"]!="postgresql":return False
    providers=tuple(p for p in os.getenv("PREFLIGHT_PROVIDERS","openai,xai,anthropic,gemini").split(",") if p in ("openai","xai","anthropic","gemini","groq","openrouter"))
    for provider in providers:
        print("EUREKA_PREFLIGHT checking "+provider,flush=True)
        try:
            prefix={"openai":"OPENAI","xai":"XAI","anthropic":"ANTHROPIC","gemini":"GEMINI","groq":"GROQ","openrouter":"OPENROUTER"}[provider]
            missing=[prefix+s for s in (("_API_KEY",) if provider in ("groq","openrouter") else ("_API_KEY","_MODEL")) if not os.getenv(prefix+s)]
            if missing:
                results[provider]="missing "+",".join(missing)
                print("EUREKA_PREFLIGHT "+provider+" "+results[provider],flush=True)
                continue
            answer=ask("Connectivity tester","Reply with the single word READY.",provider)
            results[provider]="ok" if answer and answer.strip() else "empty"
        except urllib.error.HTTPError as exc:
            results[provider]="HTTP "+str(exc.code)
            try:
                body=json.loads(exc.read(16384))
                err=body.get("error",{})
                if isinstance(err,dict):
                    message=str(err.get("message","")).lower()
                    for label,terms in {"billing":("credit balance","billing","payment","insufficient quota"),"model":("model not found","invalid model","model does not exist","unsupported model"),"authentication":("invalid api key","authentication"),"overload":("overloaded","unavailable","capacity"),"request_format":("max_tokens","system message","unsupported parameter")}.items():
                        if any(term in message for term in terms):results[provider]+=" category="+label
                    for field in ("type","code","status"):
                        val=err.get(field)
                        if isinstance(val,str) and len(val)<80 and all(ch.isalnum() or ch in "_-" for ch in val):results[provider]+=" "+field+"="+val
            except Exception:pass
        except Exception as exc:
            results[provider]=type(exc).__name__
        print("EUREKA_PREFLIGHT "+provider+" "+results[provider],flush=True)
    print("EUREKA_PREFLIGHT "+json.dumps(results),flush=True)
    return all(results.get(p)=="ok" for p in providers)
if __name__=="__main__":
    raise SystemExit(0 if run() else 1)
