"""Bounded, curated open-problem research agenda; no claim of novelty."""
AGENDA=(
("Collatz conjecture","Investigate whether residue-class stopping-time bounds for the Collatz map can be strengthened using exact finite certificates; identify known bounds, propose a precise lemma and seek counterexamples."),
("Goldbach conjecture","Investigate a narrowly stated obstruction to improving explicit bounds for binary Goldbach representations using sieve methods; distinguish known results from a new conjecture."),
("P versus NP","Investigate a restricted circuit lower-bound question for explicit Boolean functions; identify known proof barriers and formulate a falsifiable intermediate lemma."),
("Odd perfect numbers","Investigate whether known divisibility constraints on odd perfect numbers imply a stronger exclusion for a precisely specified factorization family."),
("Erdos–Straus conjecture","Investigate uncovered residue classes for the equation 4/n=1/x+1/y+1/z in positive integers; seek exact parametric identities or counterexamples to proposed identities.")
)
def seed(connect,submit):
    with connect() as c:
        existing={r[0] for r in c.execute("SELECT question FROM missions")}
        active=c.execute("SELECT COUNT(*) FROM missions WHERE status IN ('queued','running')").fetchone()[0]
    for name,q in AGENDA:
        if active>=2:break
        question=name+": "+q
        if question not in existing:
            submit(question)
            active+=1
