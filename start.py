import os, subprocess, sys, time, signal
children=[]
boot_started=time.monotonic()
if os.getenv("EUREKA_BOOT_TESTS","fast").strip().lower()=="full":
    # Previous behaviour: full offline regression suite at every boot (isolated temporary databases).
    test_env=dict(os.environ)
    test_env.pop("DATABASE_URL",None)
    validation=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],timeout=90,env=test_env)
    print("EUREKA_RELEASE_VALIDATION "+("PASS" if validation.returncode==0 else "FAIL"),flush=True)
    if validation.returncode!=0:sys.exit(validation.returncode)
else:
    # Fast boot: the full suite runs in CI on every push/PR; here only check what can differ in
    # production (imports, core routes, storage reachability and core tables). Runs in a child
    # process so this supervisor holds no database connections or app state.
    validation=subprocess.run([sys.executable,"-m","boot_check"],timeout=90)
    print("EUREKA_RELEASE_VALIDATION "+("PASS" if validation.returncode==0 else "FAIL")+" mode=fast",flush=True)
    if validation.returncode!=0:sys.exit(validation.returncode)
os.environ["EUREKA_BOOT_VALIDATION_S"]="%.1f"%(time.monotonic()-boot_started)
os.environ["EUREKA_BOOT_MODE"]="full" if os.getenv("EUREKA_BOOT_TESTS","fast").strip().lower()=="full" else "fast"
def stop(*args):
    for p in children:
        if p.poll() is None:p.terminate()
    for p in children:
        try:p.wait(timeout=10)
        except subprocess.TimeoutExpired:p.kill()
    sys.exit(0)
signal.signal(signal.SIGTERM,stop)
signal.signal(signal.SIGINT,stop)
if os.getenv("EXTERNAL_AGENTS","false").lower()=="true":
    from engine import connect
    from security_research import seed
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        seed(c)
        from frontier_catalogue import seed as seed_frontier
        seed_frontier(c)
    import json
    from pathlib import Path
    from formal_catalog import import_manifest
    with (Path(__file__).resolve().parent / 'catalogues' / 'formal_beta.json').open(encoding='utf-8') as manifest:
        import_manifest(json.load(manifest), apply=True)
children.append(subprocess.Popen([sys.executable,"-m","gunicorn","--bind","0.0.0.0:"+os.getenv("PORT","8000"),"--graceful-timeout","20","app:app"]))
print("EUREKA_BOOT mode="+os.environ["EUREKA_BOOT_MODE"]+" validation_s="+os.environ["EUREKA_BOOT_VALIDATION_S"]+" gunicorn_spawn_s=%.1f"%(time.monotonic()-boot_started),flush=True)
if os.getenv("RESEARCH_PREFLIGHT","false").lower()=="true":
    # Avoid spending research allowance on repeated deploy connectivity probes.
    print("EUREKA_PREFLIGHT deferred to research worker",flush=True)
mode=os.getenv("EUREKA_COMPUTE_MODE","external").strip().lower()
if mode not in ("external","hybrid"):
    raise SystemExit("Invalid EUREKA_COMPUTE_MODE")
print("EUREKA_COMPUTE_MODE "+mode,flush=True)
if mode=="hybrid" and os.getenv("LIVE_RESEARCH","false").lower()=="true":
    if not os.getenv("OPENROUTER_API_KEY"):
        print("Live research configuration incomplete",flush=True)
    else:
        children.append(subprocess.Popen([sys.executable,"engine.py"]))
if os.getenv("EXTERNAL_AGENTS","false").lower()=="true" and os.getenv("RESEARCH_SCHEDULER","true").lower()=="true":
    children.append(subprocess.Popen([sys.executable,"-m","research_scheduler"]))
if os.getenv("NOTIFICATION_SCHEDULER","false").lower()=="true":
    children.append(subprocess.Popen([sys.executable,"-m","notification_worker","--loop"]))
if os.getenv("KEPLER_NATIVE_ENABLED","false").lower()=="true":
    if os.getenv("EXTERNAL_AGENTS","false").lower()!="true" or not (os.getenv("KEPLER_AGENT_TOKEN") or os.getenv("KEPLER_INTERNAL_ACTIVATION","false").lower()=="true"):
        print("KEPLER activation blocked: external agents or existing credential unavailable",flush=True)
    else:
        children.append(subprocess.Popen([sys.executable,"-m","kepler_worker"]))
if os.getenv("CONTINUOUS_RESEARCH_ENABLED")=="1":
    children.append(subprocess.Popen([sys.executable,"-m","continuous_ingestion_schedule","--loop"]))
# Public proof metadata only; no paid inference or execution of upstream code.
if os.getenv("EXTERNAL_AGENTS","false").lower()=="true" and os.getenv("PROOF_FRONTIER_ENABLED","1")=="1":
    children.append(subprocess.Popen([sys.executable,"-m","proof_frontier_sync"]))
while children[0].poll() is None:
    for p in children[1:]:
        if p.poll() is not None and not getattr(p,"reported",False):
            print("EUREKA_BACKGROUND_PROCESS_EXIT "+str(p.returncode),flush=True)
            p.reported=True
            p.restart_at=time.monotonic()+300
        elif p.poll() is not None and time.monotonic()>=p.restart_at:
            children[children.index(p)]=subprocess.Popen(p.args)
    time.sleep(2)
stop()
