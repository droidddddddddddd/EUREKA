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
    for provider in ("openai","xai","anthropic","gemini"):
        print("EUREKA_PREFLIGHT checking "+provider,flush=True)
        try:
            answer=ask("Connectivity tester","Reply with the single word READY.",provider)
            results[provider]="ok" if answer and answer.strip() else "empty"
        except urllib.error.HTTPError as exc:
            results[provider]="HTTP "+str(exc.code)
        except Exception as exc:
            results[provider]=type(exc).__name__
        print("EUREKA_PREFLIGHT "+provider+" "+results[provider],flush=True)
    print("EUREKA_PREFLIGHT "+json.dumps(results),flush=True)
    return all(results.get(p)=="ok" for p in ("openai","xai","anthropic","gemini"))
if __name__=="__main__":
    raise SystemExit(0 if run() else 1)
