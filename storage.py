import os,re,sqlite3
class Row:
    def __init__(self,cur,values):
        self.names=[d.name for d in cur.description]; self.values=values
    def keys(self):return self.names
    def __getitem__(self,k):return self.values[self.names.index(k)] if isinstance(k,str) else self.values[k]
    def __iter__(self):return iter(self.values)
class Postgres:
    def __init__(self,url):
        import psycopg
        self.conn=psycopg.connect(url,row_factory=lambda cur:lambda values:Row(cur,values))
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
        return self.conn.execute(sql.replace("%","%%").replace("?","%s"),args) if args else self.conn.execute(sql)
    def executescript(self,sql):
        for statement in sql.split(";"):
            if statement.strip():self.execute(statement.strip())
        self.conn.commit()
    def commit(self):self.conn.commit()
    def rollback(self):self.conn.rollback()
    def executemany(self,sql,args):
        for a in args:self.execute(sql,a)
    def __enter__(self):return self
    def __exit__(self,t,v,tb):
        try:
            if t:self.conn.rollback()
            else:self.conn.commit()
        finally:self.conn.close()
class ManagedSQLite(sqlite3.Connection):
    def __exit__(self,t,v,tb):
        try:return super().__exit__(t,v,tb)
        finally:self.close()

def connect(path):
    url=os.getenv("DATABASE_URL")
    if url:return Postgres(url)
    c=sqlite3.connect(path,timeout=30,factory=ManagedSQLite);c.row_factory=sqlite3.Row
    return c
