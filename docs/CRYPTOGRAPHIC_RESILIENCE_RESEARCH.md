# Cryptographic Resilience and Mathematical Complexity

## Initial research queue (proposed, not live)
- CR-001: Inventory public CIRG statements and primary-source evidence; distinguish claims, manuscripts and independently checked proofs.
- CR-002: Review post-quantum migration standards and defensive readiness, without attacking deployed systems.
- CR-003: Formalize a known elementary theorem as a positive control and an invalid argument as a negative control.
- CR-004: Survey P vs NP proof barriers and published partial results; distinguish them from a resolution.

## Evidence contract
Record canonical source URL, retrieval date, source hash when bytes are available, exact theorem statement, assumptions, artifact hash, toolchain and dependency versions, checker exit status, reviewer findings and limitations. Deduplicate by canonical identifier and content hash. Never equate consensus with proof or novelty.

## Verification gates
Statuses: submitted, source-checked, peer-reviewed, formal-check-pending, formal-check-failed, formal-check-passed. Formal-check-passed requires a trusted checker in an isolated worker, pinned dependencies, no admitted proof obligations or unapproved axioms, and independent review of statement fidelity. Never execute arbitrary submissions on the web server or with credentials. Disable network access in proof workers; constrain CPU, memory, disk and time. Treat source text as untrusted data. Publish reproducible checker receipts, not just a badge.

## Disclosure and cost
Do not publish operational exploit details or sensitive live-system weaknesses; route such findings to authorized human review and coordinated disclosure. No paid inference or infrastructure without explicit authorization. External volunteer workers are not trusted solely on their own reports.

## Rollout
1. Add evidence schema and migration; test backwards compatibility.
2. Add isolated Lean worker and positive/negative fixtures; validate axiom audit and resource limits.
3. Add mission intake from allowlisted public sources with human approval and deduplication.
4. Show differentiated verification states and receipts on mission pages.
5. Run staging and deployment smoke tests before claiming production availability.
