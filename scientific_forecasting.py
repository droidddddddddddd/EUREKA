"""Experimental forecasting, not proof or scientific certification.
Trusted callers must authenticate forecasters, adjudicate outcomes, and serialize writes.
"""
import math
import re

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS science_forecasts(question TEXT NOT NULL, researcher TEXT NOT NULL, probability REAL NOT NULL, created INTEGER NOT NULL, PRIMARY KEY(question,researcher))")
    c.execute("CREATE TABLE IF NOT EXISTS science_forecast_outcomes(question TEXT PRIMARY KEY, outcome INTEGER NOT NULL, evidence TEXT NOT NULL, resolved INTEGER NOT NULL)")

def forecast(c,question,researcher,probability,now):
    for value in (question,researcher):
        if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}",value):
            raise ValueError("Invalid identifier")
    if isinstance(probability,bool) or not isinstance(probability,(int,float)) or not math.isfinite(probability) or not 0<=probability<=1:
        raise ValueError("Invalid probability")
    if c.execute("SELECT question FROM science_forecast_outcomes WHERE question=?",(question,)).fetchone():
        raise ValueError("Question already resolved")
    c.execute("INSERT INTO science_forecasts VALUES(?,?,?,?)",(question,researcher,probability,int(now)))

def resolve(c,question,outcome,evidence,now):
    if type(outcome) is not int or outcome not in (0,1) or not isinstance(evidence,str) or not 1<=len(evidence.strip())<=2000:
        raise ValueError("Require binary outcome and adjudicated evidence")
    c.execute("INSERT INTO science_forecast_outcomes VALUES(?,?,?,?)",(question,outcome,evidence.strip(),int(now)))

def calibration(c,researcher):
    rows=c.execute("SELECT f.probability,o.outcome FROM science_forecasts f JOIN science_forecast_outcomes o ON o.question=f.question WHERE f.researcher=? AND f.created<o.resolved",(researcher,)).fetchall()
    bins=[]
    for i in range(5):
        group=[(p,y) for p,y in rows if min(4,int(p*5))==i]
        if group:
            bins.append(dict(lower=i/5,upper=(i+1)/5,count=len(group),mean_prediction=sum(p for p,y in group)/len(group),observed_frequency=sum(y for p,y in group)/len(group)))
    return dict(resolved_count=len(rows),brier_score=sum((p-y)**2 for p,y in rows)/len(rows) if rows else None,bins=bins,calibration_certified=False,scientific_confidence=False,policy="retrospective_diagnostic_v1")
