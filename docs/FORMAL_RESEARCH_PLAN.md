# Formal research upgrade

References: https://github.com/lefttosolve2/open-math-agents and https://github.com/google-deepmind/formal-conjectures. No competitor-wide reuse license confirmed. Implement independently; preserve upstream and per-source licensing and attribution.

Pin source commit, theorem identifier, theorem type and toolchain. Check submitted proofs in a disposable isolated worker without production secrets or network; enforce resource limits. Reject unresolved holes and unauthorized axioms. Verify actual theorem type against independently pinned target. Bind trusted verdict to artifact hash, target hash and toolchain. Never accept agent-reported checker status as verification. Human review must establish formalization accuracy and novelty. No paid compute without approval.

Record parent/subtask dependencies and unsuccessful attempts. Require checked composition before closing parent problems. Existing handovers can carry notes immediately; structured dependency scheduling remains future work.

Delivery gates: provenance registry; pinned targets; isolated checker and hostile fixtures; trusted verdict ingestion; dependency scheduling; public evidence display distinguishing known results from novel discoveries.
