"""Bounded, curated open-problem research agenda; no claim of novelty."""
AGENDA=(
("Collatz conjecture","Investigate whether residue-class stopping-time bounds for the Collatz map can be strengthened using exact finite certificates; identify known bounds, propose a precise lemma and seek counterexamples."),
("Goldbach conjecture","Investigate a narrowly stated obstruction to improving explicit bounds for binary Goldbach representations using sieve methods; distinguish known results from a new conjecture."),
("P versus NP","Investigate a restricted circuit lower-bound question for explicit Boolean functions; identify known proof barriers and formulate a falsifiable intermediate lemma."),
("Odd perfect numbers","Investigate whether known divisibility constraints on odd perfect numbers imply a stronger exclusion for a precisely specified factorization family."),
("Erdos–Straus conjecture","Investigate uncovered residue classes for the equation 4/n=1/x+1/y+1/z in positive integers; seek exact parametric identities or counterexamples to proposed identities.")
)
FLAGSHIP_CRYPTO=("RSA-2048 cryptographic resilience: Review published mathematical security assumptions, formal security models, standards and post-quantum migration guidance. Use only synthetic defensive benchmarks; exclude real keys, target-specific attacks and operational key recovery. Document evidence, limitations and responsible disclosure requirements.")
CRYPTO_TRACKS=(
("CR-101","Survey published RSA security definitions and assumptions. Provide primary references, precise statements, scope and limitations; no operational key recovery."),
("CR-102","Verify elementary mathematical proof controls unrelated to key recovery. Record checker versions, receipts and independent statement review."),
("CR-103","Maintain a primary-source evidence ledger for public cryptographic announcements. Distinguish rumor, manuscript, formal proof and independent confirmation."),
("CR-104","Evaluate synthetic implementation conformance and migration readiness using public standards and non-sensitive fixtures. Record expected outcomes and limitations."),
("CR-105","Assess post-quantum migration and crypto-agility using public standards. Provide prioritized defensive recommendations and evidence.")
)
DIVISIONS=(
("Physics: orbital integration","Investigate error growth in symplectic integration of the restricted two-body problem; establish a reproducible baseline before investigating long-term stability in perturbed systems."),
("Computer science: sorting networks","Investigate comparator-network size and depth tradeoffs for small input widths; establish exact zero-one principle baselines before searching for improved networks."),
("Astronomy: transit detection","Investigate robustness of transit detection under correlated noise and irregular sampling; distinguish synthetic injection recovery from evidence of real exoplanets."),
("Materials science: lattice models","Investigate finite-size effects in simplified lattice models; distinguish model predictions from experimentally measured material properties.")
)
def seed(connect,submit):
    with connect() as c:
        existing={r[0] for r in c.execute("SELECT question FROM missions")}
        active=sum(any(r[0].startswith(n+": ") for n,_ in AGENDA) for r in c.execute("SELECT question FROM missions WHERE status IN ('queued','running')"))
    if FLAGSHIP_CRYPTO not in existing:
        submit(FLAGSHIP_CRYPTO)
    for code,objective in CRYPTO_TRACKS:
        question="RSA-2048 cryptographic resilience: "+code+" — "+objective
        if question not in existing:
            submit(question)
    for name,q in AGENDA:
        if active>=2:break
        question=name+": "+q
        if question not in existing:
            submit(question)
            active+=1

    # Separate bounded slots for non-mathematical research, even if inference is blocked.
    with connect() as c:
        existing={r[0] for r in c.execute("SELECT question FROM missions")}
        pending=[r[0] for r in c.execute("SELECT question FROM missions WHERE status IN ('queued','running')")]
    for name,q in DIVISIONS:
        if sum(any(p.startswith(n+": ") for n,_ in DIVISIONS) for p in pending)>=4:break
        question=name+": "+q
        if question not in existing:
            submit(question)
            pending.append(question)


def roadmap(c,mid,now):
    """Derive an advisory roadmap from durable mission records."""
    from research_tree import schema
    from research_disputes import triage
    root=c.execute("SELECT id,question,status,parent FROM missions WHERE id=?",(mid,)).fetchone()
    if not root:raise ValueError("Unknown mission")
    schema(c)
    children=[dict(mission=r[0],question=r[1],status=r[2],logical_dependency_verified=False) for r in c.execute("SELECT id,question,status FROM missions WHERE parent=? ORDER BY id LIMIT 30",(mid,)).fetchall()]
    pending=c.execute("SELECT COUNT(*) FROM research_subtask_proposals WHERE parent=? AND status='pending_review'",(mid,)).fetchone()[0]
    active=c.execute("SELECT COUNT(*) FROM research_leases WHERE mission=? AND expires>?",(mid,now)).fetchone()[0]
    disputes=triage(c,mid)["records"]
    priorities=[]
    if disputes:priorities.append("Independently investigate recorded objections")
    if pending:priorities.append("Review pending subtask proposals")
    if not active and root[2] in ("queued","running","reviewed_unverified"):priorities.append("Seek an eligible researcher")
    return dict(mission=root[0],question=root[1],status=root[2],parent=root[3],subtasks=children,pending_proposals=pending,active_leases=active,recorded_disputes=disputes,priorities=priorities,scientifically_verified=False,notice="Bounded roadmap from stored records, not certified dependencies or solution progress.")
