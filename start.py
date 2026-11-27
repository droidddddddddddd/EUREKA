import os, subprocess, sys, time, signal
children=[]
# Offline regression checks run before starting any network-facing process.
# Tests use isolated temporary databases and do not call inference providers.
validation=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],timeout=90)
print("EUREKA_RELEASE_VALIDATION "+("PASS" if validation.returncode==0 else "FAIL"),flush=True)
if validation.returncode!=0:sys.exit(validation.returncode)
def stop(*args):
    for p in children:
        if p.poll() is None:p.terminate()
    for p in children:
        try:p.wait(timeout=10)
        except subprocess.TimeoutExpired:p.kill()
    sys.exit(0)
signal.signal(signal.SIGTERM,stop)
signal.signal(signal.SIGINT,stop)
children.append(subprocess.Popen([sys.executable,"-m","gunicorn","--bind","0.0.0.0:"+os.getenv("PORT","8000"),"app:app"]))
if os.getenv("RESEARCH_PREFLIGHT","false").lower()=="true":
    subprocess.run([sys.executable,"preflight.py"],check=False)
if os.getenv("LIVE_RESEARCH","false").lower()=="true":
    if not any(os.getenv(k) for k in ("GROQ_API_KEY","OPENROUTER_API_KEY")):
        print("Live research configuration incomplete",flush=True)
        stop()
    children.append(subprocess.Popen([sys.executable,"engine.py"]))
while all(p.poll() is None for p in children):time.sleep(2)
stop()
