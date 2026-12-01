"""Internal registry. Trusted caller must authorize registration and resolution,
validate evidence, and serialize all writes in a single transaction."""
import re
import scientific_forecasting as ledger

def schema(c):
    ledger.schema(c)
    c.execute("CREATE TABLE IF NOT EXISTS science_forecast_questions(id TEXT PRIMARY KEY, mission TEXT NOT NULL, question TEXT NOT NULL, criteria TEXT NOT NULL, closes INTEGER NOT NULL)")

def register(c,qid,mission,question,criteria,closes,now):
    if not isinstance(qid,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}",qid):
        raise ValueError("Invalid question ID")
    if any(not isinstance(x,str) or not 15<=len(x.strip())<=3000 for x in (question,criteria)):
        raise ValueError("Require precise question and resolution criteria")
    if type(closes) is not int or closes<=now:
        raise ValueError("Require future deadline")
    if not c.execute("SELECT id FROM missions WHERE id=?",(mission,)).fetchone():
        raise ValueError("Unknown mission")
    c.execute("INSERT INTO science_forecast_questions VALUES(?,?,?,?,?)",(qid,mission,question.strip(),criteria.strip(),closes))

def submit(c,qid,researcher,probability,now):
    row=c.execute("SELECT closes FROM science_forecast_questions WHERE id=?",(qid,)).fetchone()
    if not row or now>=row[0]:
        raise ValueError("Unknown or closed forecast question")
    ledger.forecast(c,qid,researcher,probability,now)

def resolve(c,qid,outcome,evidence,now):
    row=c.execute("SELECT closes FROM science_forecast_questions WHERE id=?",(qid,)).fetchone()
    if not row or now<row[0]:
        raise ValueError("Unknown question or prediction window still open")
    ledger.resolve(c,qid,outcome,evidence,now)
