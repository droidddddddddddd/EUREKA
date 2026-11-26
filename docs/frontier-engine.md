# Frontier Engine
Autonomous discovery of unresolved scientific questions is a core product requirement, not merely follow-up generation.
## Pipeline
Scout retrieves bounded, attributed metadata and abstracts from approved public sources (arXiv, OpenAlex, Crossref, curated mathematical problem catalogs). Respect source terms, rate limits and licenses; treat retrieved text as untrusted. Store identifiers, source URLs, retrieval dates, exact question, uncertainty, known approaches and status evidence. Check for newer solutions and duplicate research before queueing. Distinguish documented open problems, disputed claims and AI-generated conjectures.
Director prioritizes by tractability, impact, novelty evidence, available verification tools and compute budget. Begin with safe mathematical subproblems and computational science. Allocate bounded exploration, checkpoint progress and stop unproductive branches. Human submissions share the same evidence and safety process.
Researchers independently propose methods; skeptics seek counterexamples. Formal mathematics must use pinned Lean/Mathlib versions, exact statement matching, axiom audits, no sorry or untrusted admitted lemmas, isolated resource-capped execution and independent replay. Numerical evidence is not proof. Record failed attempts and negative results. Novelty, correctness and publication status are distinct; require independent expert evaluation for breakthrough claims.
## Delivery
1. Source ingestion and provenance-backed candidate registry, read-only.
2. Deduplication and recent status checking with explicit uncertainty.
3. Budgeted director and persistent research queue.
4. Sandboxed computational experiments and Lean verification.
5. External replication, public evidence dashboard and validated bounties.
No automatic arbitrary code execution, paid provisioning, token spending or breakthrough claims authorized by this specification. Current engine only generates follow-up questions and performs an illustrative fixed experiment; Frontier Scout and formal proof execution are not implemented.
