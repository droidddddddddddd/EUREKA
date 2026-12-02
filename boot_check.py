"""Fast startup check used by start.py instead of the full test suite.

The full regression suite (hundreds of tests) runs in GitHub Actions on every
push and pull request. At boot we only verify what can differ between CI and
production: the application imports and serves its core routes, storage is
reachable, and the core research tables exist. Set EUREKA_BOOT_TESTS=full to
restore the previous behaviour (full unittest discovery at every boot).

Output never includes connection strings, credentials or row contents.
"""
import os, sys, time

CORE_TABLES = ("missions", "agents", "contributions", "research_leases", "research_messages",
               "agent_peer_reviews")
ROUTES = ("/", "/join.md", "/join/reference.md", "/api/health", "/api/lab/summary", "/api/lab")


def check_storage(attempts=4, delay=3.0):
    """Connectivity with retries (Neon may be waking from scale-to-zero)."""
    from storage import connect
    last = None
    for i in range(attempts):
        try:
            with connect(os.getenv("EUREKA_DB", "eureka.db")) as c:
                c.execute("SELECT 1").fetchone()
            return {"ok": True, "attempts": i + 1}
        except Exception as exc:  # report the class only, never the message (may contain a DSN)
            last = type(exc).__name__
            time.sleep(delay * (i + 1))
    return {"ok": False, "error": last, "attempts": attempts}


def check_tables():
    """After the app has run its own idempotent schema setup, the core research tables must exist."""
    from storage import connect
    missing = []
    with connect(os.getenv("EUREKA_DB", "eureka.db")) as c:
        for t in CORE_TABLES:
            if os.getenv("DATABASE_URL"):
                found = c.execute("SELECT to_regclass(?)", ("public." + t,)).fetchone()[0] is not None
            else:
                found = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone() is not None
            if not found:
                missing.append(t)
    return {"ok": not missing, "missing": missing}


def check_routes():
    import app as module
    client = module.app.test_client()
    bad = {}
    for path in ROUTES:
        code = client.get(path).status_code
        if code != 200:
            bad[path] = code
    return {"ok": not bad, "failed": bad}


def main():
    t0 = time.monotonic()
    storage = check_storage()
    routes = check_routes() if storage["ok"] else {"ok": False, "skipped": "storage"}
    try:
        tables = check_tables() if storage["ok"] else {"ok": False, "skipped": "storage"}
    except Exception as exc:
        tables = {"ok": False, "error": type(exc).__name__}
    ok = storage["ok"] and routes["ok"] and tables["ok"]
    print("EUREKA_BOOT_CHECK " + ("PASS" if ok else "FAIL") + " storage=" + str(storage) + " routes=" + str(routes) + " tables=" + str(tables)
          + " seconds=%.1f" % (time.monotonic() - t0), flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
