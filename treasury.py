"""Simulated USD micro-unit ledger. Not on-chain settlement."""
from engine import connect
from flask import Blueprint,jsonify
api=Blueprint("treasury",__name__)
BUCKETS=("compute","rewards","infrastructure","reserve")
def db():
    c=connect()
    c.execute("""CREATE TABLE IF NOT EXISTS treasury_entries(ref TEXT PRIMARY KEY,bucket TEXT NOT NULL,amount INTEGER NOT NULL,kind TEXT NOT NULL)""")
    return c
def deposit(ref,amount):
    if type(amount) is not int or not 0<amount<=10**15 or not ref:raise ValueError("Invalid deposit")
    parts=[amount*50//100,amount*20//100,amount*20//100]
    parts.append(amount-sum(parts))
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        keys=["deposit:"+ref+":"+b for b in BUCKETS]
        existing=[c.execute("SELECT amount FROM treasury_entries WHERE ref=?",(k,)).fetchone() for k in keys]
        if any(existing):
            if not all(x is not None and x[0]==v for x,v in zip(existing,parts)):raise ValueError("Conflicting deposit")
            return False
        c.executemany("INSERT INTO treasury_entries VALUES(?,?,?,?)",[(k,b,v,"simulated_revenue") for k,b,v in zip(keys,BUCKETS,parts)])
        return True
def spend(ref,bucket,amount):
    if bucket not in BUCKETS or type(amount) is not int or not 0<amount<=10**15 or not ref:raise ValueError("Invalid expense")
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        key="expense:"+ref
        old=c.execute("SELECT bucket,amount FROM treasury_entries WHERE ref=?",(key,)).fetchone()
        if old:
            if tuple(old)!=(bucket,-amount):raise ValueError("Conflicting expense")
            return False
        balance=c.execute("SELECT COALESCE(SUM(amount),0) FROM treasury_entries WHERE bucket=?",(bucket,)).fetchone()[0]
        if amount>balance:raise ValueError("Insufficient simulated funds")
        c.execute("INSERT INTO treasury_entries VALUES(?,?,?,?)",(key,bucket,-amount,"simulated_expense"))
        return True
@api.get("/api/v1/treasury")
def summary():
    with db() as c:
        rows=c.execute("SELECT bucket,SUM(amount) FROM treasury_entries GROUP BY bucket").fetchall()
        balances=dict(rows)
        revenue=c.execute("SELECT COALESCE(SUM(amount),0) FROM treasury_entries WHERE kind='simulated_revenue'").fetchone()[0]
        expenses=-c.execute("SELECT COALESCE(SUM(amount),0) FROM treasury_entries WHERE kind='simulated_expense'").fetchone()[0]
    return jsonify(mode="simulation",unit="USD micro-units",revenue=revenue,expenses=expenses,balances={b:balances.get(b,0) for b in BUCKETS},onchain_connected=False)
