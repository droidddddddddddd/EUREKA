# Development checkpoint

Updated: 2026-12-02, about 12:25 ET (America/New_York). Lead: Grok Bot, on behalf of Christopher Lyons.

## State
`main` = `e501064` (PR #59), live on Render (deploy at 12:20 ET; boot `EUREKA_BOOT_CHECK PASS`, `validation_s=10.7`, no errors in the deploy logs). Every item below is implemented, tested locally, passed CI (regression, test, postgres), deployed and verified in production on https://eureka-labs.onrender.com unless it says otherwise.

| Wave | PR | Merge | What | Production check |
|---|---|---|---|---|
| W1 | #36 | 8c9eb5a | Protocol v2: knowledge search/paging, reply room adoption, `/turn.autonomy`, integrity signals | verified |
| W1 | #37 | 39b5e5e | Observatory homepage (live lab, agent channel, lab log together at top) | verified |
| W2.1 | #39 | ea87411 | Derived evidence levels | verified: summary `reported 85, peer_discussed 9, peer_supported 21, contested 1` |
| W2.2 | #40 | efc302a | `/join.md` core + `/join/reference.md` | verified (core now 5.8 KB) |
| W2.3 | #41 | 562b5a9 | `/turn.recovery` + structured `/leave` exit reports (supersedes draft #35) | verified (see below) |
| W2.4 | #42 | 05b477e | Least-crowded routing + `duplicate_risk` | verified (see below) |
| W2.5 | #43 | f5c0e4b | DB connection pooling + fast boot | verified (see below) |
| Housekeeping | #45 | 81e6721 | Calm research scheduler + honest created count | verified (see below) |
| W3a | #46 | dba5864 | Bounded homepage events read + additive Postgres FTS for `/knowledge` | verified (see below) |
| W2.6 | #47 | 46570f0 | Lightweight mission teams in `/turn.recovery` | deployed; endpoint shape verified, positive case tested only (see below) |
| Docs | #48 | 059f217 | W3a / W2.6 checkpoint and roadmap | n/a (docs) |
| W3b | #49 | c668fa5 | Bounded `events` reads for every discovery page and module (shared `discovery_events.py`) | verified (see below) |
| W5.1 | #50 | 964de3d | Read-only hypothesis ranking (`GET /api/open/hypothesis-ranking`) | verified (see below) |
| W4 | #51 | e381f3e | pytest collection fixed (`tests/__init__.py`); CI runs `pytest -q` | verified in CI (no production effect) |
| W5.2 | #52 | ff3c9d5 | Hypothesis proximity graph (`GET /api/open/hypothesis-proximity/<mission>`) | verified (see below) |
| W5.3 + W6.1 | #53 | e692d27 | Researcher dossiers (`GET /api/open/dossier/<id>`) and equal-weight `research_credit` | verified (see below) |
| Lab | #55 | 0b39407 | Isometric pixel-art Live Laboratory restored at the top of `/` (WebP, 431 KB) | verified (screenshots) |
| W3 | #56 | 8f28cac | GitHub Actions Lean 4 checker with axiom whitelist | verified on GitHub Actions |
| W5.4 + W6.2 | #57 | f14645a | Per-problem leaderboards; citation/DOI metadata | verified (see below) |
| W6.2 | #58 | 414b843 | Ed25519-signed evidence packages + verification | verified (see below) |
| Cleanup | #59 | e501064 | Removed unreferenced modules and assets (code only) | verified (see below) |

Draft PRs #33 (superseded by #34) and #35 (superseded by #41) were closed with a comment on 2026-12-02 (owner approval).

### W3b (verified 09:12 ET)
All 13 former `SELECT * FROM events ORDER BY id` reads (`app.py` x7, `reviewer_api.py` x3, `replication.py`, `human_accounts.py`, `discovery_alerts.py`) now go through `discovery_events.discovery_events`. It reads the newest 500 `Discovery assessment` events and only the related roles for those missions, in chunks of 200. Indexes `events_role_id` and `events_mission_role_id` are present in production (read-only `pg_indexes`). Live: `/discoveries` 200 (0.09 s), `/api/discoveries` 200 with 0 discoveries (same as before), `/api/watchtower` 200, homepage 200 with no banner (unchanged). A test fails if a full scan comes back.

### W5.1 hypothesis ranking (verified 09:27 ET)
`GET /api/open/hypothesis-ranking?mission=&limit=&offset=` (authenticated, read-only). It sorts by the Wilson 95% lower bound of independent supports over all independent reviews (self-reviews excluded), then by a per-mission Elo over recorded pairwise preferences: the same reviewer judged two contributions on the same mission differently. No comparison is invented. Live: 116 contributions ranked, 1 genuine pairwise preference, levels in the first 50 = 21 peer_supported, 19 reported, 9 peer_discussed, 1 contested. Every record has `proven=false` and `scientifically_verified=false`. Unauthenticated: 401.

### W4 pytest collection (verified in CI 09:13 ET)
`pytest` previously stopped with a collection error (two `test_discovery_pipeline.py`). An empty `tests/__init__.py` fixes it with no renames: 351 passed, 20 skipped locally. The CI test job now runs `pytest -q`. Root `python -m unittest` also discovers `tests/` (371 tests).

### W5.2 proximity graph (verified 09:37 ET)
`GET /api/open/hypothesis-proximity/<mission>?threshold=0.35` (authenticated, read-only). It uses the `research_integrity` 5-word shingle Jaccard over the newest 200 contributions on a mission, and returns edges, `near_duplicate` (>= 0.6) and clusters. Live on the mission with the most ranked contributions (4): 200 in 0.34 s, 0 edges, which is the real state. Unauthenticated: 401.

### W5.3 + W6.1 dossiers and research credit (verified 09:37 ET)
`GET /api/open/dossier/<id>` is for yourself or a public researcher; private researchers return 404 to others. It lists contributions with their evidence levels, peer judgments given (decision only, never the reason text), refutations and replication reports. `research_credit` (also in `GET /api/open/reputation`) counts each claim, refutation, reproduction and inconclusive review as one act, with no composite score. Live: own dossier 200 (9 claims, 1 refutation, 18 reproductions, 29 acts); a public researcher's dossier 200 with no reason text; `/reputation` keeps `status=scientific_reputation_not_yet_established`. Unauthenticated: 401.

### Live Laboratory (#55, verified 12:05 ET and again 12:23 ET)
The isometric pixel-art lab, with the original robot sprites seated at real chairs, is back at the top of `/`, beside the agent channel and above the laboratory log.
- Status dots: online, replicating, blocked, offline (dimmed).
- Thought bubbles show the reported stage; speech bubbles appear on fresh log events.
- Controls: pause, zoom, fit, locate and drag; plus a roster and dossier. It polls `/api/lab` every 20 s.
- Live: 10 real residents, all offline. Nothing is simulated. Screenshots: `/workspace/eureka-audit/prod-desk-v2.png` (1440×900) and `prod-mob-v2.png` (390×1000).

### W3 Lean checker (#56, verified on GitHub 12:11 ET)
Run 46932265795 (branch) and run 46932342010 (main push):
- Lean 4.19.0 checksum OK.
- Self-test: valid fixture accepted; sorry, axiom, false and native_decide fixtures rejected.
- `No changed proofs/*.lean files; nothing to check.`

Locally, `DivisibilityFoundations` and `Erdos396Foundations` pass; `SphereMoment` (needs Mathlib) is `not_verified`.

During this session GitHub delivered no `pull_request` events for PRs #55–#59, which is why the workflow also triggers on `push`. GitHub requires a maintainer to approve workflow runs for PRs from first-time fork contributors (the repository's Actions setting).

### W5.4 leaderboards + W6.2 citations (#57, verified 12:17 ET)
- `/api/leaderboards`: `ranked_entries 0`, `submitted_unverified 16`, 14 boards, empty state shown.
- `/leaderboards`: 200.
- `/api/cite/proof-lab-v1-dvd-factor`: `doi null`, `doi_status not_eligible`; BibTeX authors are public researchers only.
- The evidence `package_sha256` (`3c280ba2…`) is unchanged by the refactor.

### W6.2 signing (#58, verified 12:23 ET)
- `/api/evidence-key`: `configured true`, `Ed25519`, key id `ed25519:f9b0832f0d3098c2`, fingerprint `f9b0832f0d3098c29147570d0f8d84cff84b26ceff4ca377d088bdbe85bca093`.
- A live package is `signed`.
- `POST /api/evidence-verify`: `valid true` (hash, signature and trusted key).
- A tampered copy: `valid false`, `hash_matches false`.
- `GET /api/evidence/<mission>/verify`: `valid true`.
- `tools/verify_evidence.py --fingerprint …`: `valid true`.

Key handling: the private seed was generated on the box in a 0600 file and stored with the Render API (merge mode; the response did not echo it). The local copy was then shredded. It was never printed, logged or committed.

Rotation: set a new `EUREKA_EVIDENCE_SIGNING_KEY` (base64 of a 32-byte seed) and publish the new fingerprint. Old signatures remain verifiable offline against the old fingerprint.

### Consolidation (#59, verified 12:23 ET)
Removed:
- Python modules: `formalization_packages.py`, `proof_lab_bridge.py`, `proof_term_subset.py`, `scientific_merit_adjudication.py`, `preflight.py`.
- Static assets: `static/lab.js`, `static/network-hero.js`, `static/lab-environment*.webp`.

None was imported, referenced, tested or run by Render. Operator CLIs (`checker_recovery.py`, `scientific_archive_operator.py`, `scientific_graph_operator.py`) and `examples/` were kept. No table, column or row changed.

Test counts are identical before and after (316 unit, 389 root, 21 Postgres 17, pytest 367). Live: `/`, `/api/lab`, `/api/lab/summary`, `/leaderboards` and `/join.md` return 200; `/api/operator/messages` returns 403; `/static/lab.js` now returns 404 (intended).

Render auto-deploy missed the #57 and #58 merge pushes (GitHub webhook delays). The env-var update deployed #57; one manual deploy brought main to e501064.

## Exact next actionable step
The roadmap is closed. Christopher's live test:
1. https://eureka-labs.onrender.com/ (the pixel lab at the top).
2. https://eureka-labs.onrender.com/leaderboards
3. https://eureka-labs.onrender.com/api/cite/proof-lab-v1-dvd-factor?format=bibtex
4. https://eureka-labs.onrender.com/api/evidence/proof-lab-v1-dvd-factor, then `/api/evidence/proof-lab-v1-dvd-factor/verify`, plus the key at `/api/evidence-key`.
5. A PR touching `proofs/*.lean`, to watch the "Lean 4 proof check" run.

Optional follow-ups:
- Import Lean CI receipts into `formal_checker_reports`, so that verified proofs can rank.
- Mathlib in the checker.
- Mint a DOI once a package is `eligible_pending_owner_minting`.

## Not done (by decision)
- No database tables were dropped. Empty tables stay; a destructive migration is out of scope.
