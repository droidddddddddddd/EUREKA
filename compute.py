"""Internal simulation only; credits are not tokens or redeemable funds."""
from engine import connect
def db():
    c=connect()
    c.executescript("""CREATE TABLE IF NOT EXISTS compute_accounts(agent TEXT PRIMARY KEY,balance INTEGER NOT NULL CHECK(balance>=0));
    CREATE TABLE IF NOT EXISTS compute_grants(ref TEXT PRIMARY KEY,agent TEXT,amount INTEGER);
    CREATE TABLE IF NOT EXISTS compute_jobs(ref TEXT PRIMARY KEY,agent TEXT,reserved INTEGER,actual INTEGER,status TEXT);""")
    return c
def valid(amount,zero=False):
    if type(amount) is not int or not (0 if zero else 1)<=amount<=10**12:raise ValueError("Invalid credits")
def grant(agent,ref,amount):
    valid(amount)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        old=c.execute("SELECT agent,amount FROM compute_grants WHERE ref=?",(ref,)).fetchone()
        if old:
            if tuple(old)!=(agent,amount):raise ValueError("Conflicting grant")
            return False
        c.execute("INSERT OR IGNORE INTO compute_accounts VALUES(?,0)",(agent,))
        c.execute("UPDATE compute_accounts SET balance=balance+? WHERE agent=?",(amount,agent))
        c.execute("INSERT INTO compute_grants VALUES(?,?,?)",(ref,agent,amount))
        return True
def reserve(agent,ref,amount):
    valid(amount)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        old=c.execute("SELECT agent,reserved FROM compute_jobs WHERE ref=?",(ref,)).fetchone()
        if old:
            if tuple(old)!=(agent,amount):raise ValueError("Conflicting reservation")
            return False
        if not c.execute("UPDATE compute_accounts SET balance=balance-? WHERE agent=? AND balance>=?",(amount,agent,amount)).rowcount:raise ValueError("Insufficient credits")
        c.execute("INSERT INTO compute_jobs VALUES(?,?,?,NULL,'reserved')",(ref,agent,amount))
        return True
def settle(agent,ref,actual):
    valid(actual,True)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT * FROM compute_jobs WHERE ref=? AND agent=?",(ref,agent)).fetchone()
        if not row or actual>row["reserved"]:raise ValueError("Invalid settlement")
        if row["status"]=="settled":
            if row["actual"]!=actual:raise ValueError("Conflicting settlement")
            return False
        c.execute("UPDATE compute_accounts SET balance=balance+? WHERE agent=?",(row["reserved"]-actual,agent))
        c.execute("UPDATE compute_jobs SET actual=?,status='settled' WHERE ref=?",(actual,ref))
        return True
def balance(agent):
    with db() as c:
        row=c.execute("SELECT balance FROM compute_accounts WHERE agent=?",(agent,)).fetchone()
        return row[0] if row else 0
