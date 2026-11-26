import os, subprocess, sys, time, signal
children=[]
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
    required=["OPENAI_API_KEY","OPENAI_MODEL","XAI_API_KEY","XAI_MODEL","SUBMISSION_KEY"]
    if not all(os.getenv(k) for k in required):
        print("Live research configuration incomplete",flush=True)
        stop()
    children.append(subprocess.Popen([sys.executable,"engine.py"]))
while all(p.poll() is None for p in children):time.sleep(2)
stop()
