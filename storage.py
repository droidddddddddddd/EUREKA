import os,re,sqlite3,threading,atexit
class Row:
    def __init__(self,cur,values):
        self.names=[d.name for d in cur.description]; self.values=values
    def keys(self):return self.names
    def __getitem__(self,k):return self.values[self.names.index(k)] if isinstance(k,str) else self.values[k]
    def __iter__(self):return iter(self.values)

def _row_factory(cur):
    return lambda values:Row(cur,values)

# --- Connection pooling (W2 "DB pooling") -------------------------------------
# One small pool per process, created lazily (fork-safe: keyed by PID), so
# gunicorn workers and background subprocesses never share sockets.
# Neon-friendly defaults: min_size=0 and a short max_idle so idle connections
# close and Neon can still scale the compute to zero; every checkout is checked
# (one cheap round trip) so connections dropped by Neon suspend/restart are
# replaced transparently. EUREKA_DB_POOL=off restores one connection per use.
_pool=None
_pool_pid=None
_pool_lock=threading.Lock()

def pool_enabled():
    return os.getenv("EUREKA_DB_POOL","on").strip().lower() not in ("0","off","false","no")

def _int_env(name,default):
    try:return int(os.getenv(name,default))
    except ValueError:return default

def _get_pool(url):
    global _pool,_pool_pid
    pid=os.getpid()
    if _pool is not None and _pool_pid==pid:return _pool
    with _pool_lock:
        if _pool is not None and _pool_pid==pid:return _pool
        from psycopg_pool import ConnectionPool
        # prepare_threshold=None: no server-side prepared statements, safe with PgBouncer/Neon pooler.
        _pool=ConnectionPool(url,min_size=0,max_size=max(1,_int_env("EUREKA_DB_POOL_MAX",8)),
            kwargs={"row_factory":_row_factory,"prepare_threshold":None},
            check=ConnectionPool.check_connection,max_idle=float(_int_env("EUREKA_DB_POOL_MAX_IDLE_S",120)),
            max_lifetime=1800.0,timeout=float(_int_env("EUREKA_DB_POOL_TIMEOUT_S",20)),
            reconnect_timeout=60.0,num_workers=1,name="eureka",open=True)
        _pool_pid=pid
        return _pool

def close_pool(timeout=5.0):
    """Close this process's pool (idempotent). Registered with atexit."""
    global _pool,_pool_pid
    with _pool_lock:
        p,pid=_pool,_pool_pid
        _pool,_pool_pid=None,None
    if p is not None and pid==os.getpid():
        try:p.close(timeout=timeout)
        except Exception:pass
atexit.register(close_pool)

def pool_stats():
    """Non-sensitive pool health for /api/health."""
    if not os.getenv("DATABASE_URL"):return {"enabled":False,"reason":"sqlite"}
    if not pool_enabled():return {"enabled":False,"reason":"EUREKA_DB_POOL=off"}
    p=_pool if _pool_pid==os.getpid() else None
    if p is None:return {"enabled":True,"opened":False}
    s=p.get_stats()
    keep=("pool_min","pool_max","pool_size","pool_available","requests_waiting","requests_num","requests_errors","connections_num","connections_errors","connections_lost","returns_bad")
    return dict({k:s.get(k,0) for k in keep},enabled=True,opened=True,ddl_statements_cached=len(_ddl_done))

# --- Idempotent DDL cache ------------------------------------------------------
# Many request paths re-run CREATE TABLE/INDEX IF NOT EXISTS on every call, each a
# network round trip to Neon. Once such a statement has been COMMITTED in this
# process it is skipped. Pending statements are only recorded on commit, so a
# rolled-back creation is retried next time. EUREKA_DDL_CACHE=off disables this.
_ddl_done=set()
_DDL=re.compile(r"^\s*CREATE\s+(UNIQUE\s+)?(TABLE|INDEX)\s+IF\s+NOT\s+EXISTS\b",re.I)
def _ddl_cache_enabled():
    return os.getenv("EUREKA_DDL_CACHE","on").strip().lower() not in ("0","off","false","no")

class _NoopCursor:
    rowcount=-1
    description=None
    def fetchone(self):return None
    def fetchall(self):return []
    def __iter__(self):return iter(())

class Postgres:
    def __init__(self,url):
        self._url_key=hash(url)
        self._pooled=pool_enabled()
        self._pending_ddl=[]
        if self._pooled:
            self._pool=_get_pool(url)
            self.conn=self._pool.getconn()
        else:
            import psycopg
            self._pool=None
            self.conn=psycopg.connect(url,row_factory=_row_factory)
    def execute(self,sql,args=()):
        if sql=="BEGIN IMMEDIATE":
            # Serialize ledger and task mutations across processes.
            return self.conn.execute("SELECT pg_advisory_xact_lock(726104)")
        sql=sql.replace("INTEGER PRIMARY KEY","BIGSERIAL PRIMARY KEY").replace(" INTEGER"," BIGINT").replace("rowid","seq")
        if "CREATE TABLE IF NOT EXISTS missions(" in sql:
            sql=sql.replace("missions(id TEXT PRIMARY KEY","missions(seq BIGSERIAL UNIQUE,id TEXT PRIMARY KEY")
        if sql.startswith("INSERT OR IGNORE INTO missions VALUES"):
            sql=sql.replace("INSERT OR IGNORE INTO missions VALUES","INSERT INTO missions(id,question,status,parent) VALUES")+" ON CONFLICT DO NOTHING"
        elif sql.startswith("INSERT OR IGNORE"):
            sql=sql.replace("INSERT OR IGNORE","INSERT",1)+" ON CONFLICT DO NOTHING"
        elif sql.startswith("INSERT OR REPLACE INTO leases"):
            sql=sql.replace("INSERT OR REPLACE","INSERT",1)+" ON CONFLICT(mission) DO UPDATE SET agent=EXCLUDED.agent,expires=EXCLUDED.expires"
        ddl=not args and _ddl_cache_enabled() and _DDL.match(sql) is not None
        if ddl:
            key=(self._url_key," ".join(sql.split()))
            if key in _ddl_done:return _NoopCursor()
            self._pending_ddl.append(key)
        return self.conn.execute(sql.replace("%","%%").replace("?","%s"),args) if args else self.conn.execute(sql)
    def executescript(self,sql):
        for statement in sql.split(";"):
            if statement.strip():self.execute(statement.strip())
        self.commit()
    def commit(self):
        self.conn.commit()
        _ddl_done.update(self._pending_ddl);self._pending_ddl=[]
    def rollback(self):
        self.conn.rollback();self._pending_ddl=[]
    def executemany(self,sql,args):
        for a in args:self.execute(sql,a)
    def close(self):
        conn,self.conn=self.conn,None
        if conn is None:return
        if self._pooled:
            # Roll back anything uncommitted here (the pool would too, but it logs the connection
            # repr, which includes the host and user); the pool discards broken connections.
            try:
                from psycopg.pq import TransactionStatus
                if conn.info.transaction_status in (TransactionStatus.INTRANS,TransactionStatus.INERROR):conn.rollback()
            except Exception:pass
            self._pending_ddl=[]
            try:self._pool.putconn(conn)
            except Exception:
                try:conn.close()
                except Exception:pass
        else:conn.close()
    def __enter__(self):return self
    def __exit__(self,t,v,tb):
        try:
            if t:
                try:self.rollback()
                except Exception:
                    # A lost connection cannot roll back; keep the original error. The pool discards it.
                    self._pending_ddl=[]
            else:self.commit()
        finally:self.close()
    def __del__(self):
        # Safety net for code paths that never close: return the connection to the pool.
        try:
            if getattr(self,"conn",None) is not None:self.close()
        except Exception:pass
class ManagedSQLite(sqlite3.Connection):
    def __exit__(self,t,v,tb):
        try:return super().__exit__(t,v,tb)
        finally:self.close()

def connect(path):
    url=os.getenv("DATABASE_URL")
    if url:return Postgres(url)
    c=sqlite3.connect(path,timeout=30,factory=ManagedSQLite);c.row_factory=sqlite3.Row
    return c
