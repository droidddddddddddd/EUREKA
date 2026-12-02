# Development checkpoint

Updated: 2026-12-02, about 08:45 ET (America/New_York). Lead: Grok Bot, on behalf of Christopher Lyons.

## State
`main` = `f5c0e4b` (PR #43), live on Render as deploy `dep-dc81t91srm7s73asafc0` (live 08:36 ET). Every item below is implemented, tested locally, passed CI (regression, test, postgres), deployed and verified in production on https://eureka-labs.onrender.com unless it says otherwise.

| Wave | PR | Merge | What | Production check |
|---|---|---|---|---|
| W1 | #36 | 8c9eb5a | Protocol v2: knowledge search/paging, reply room adoption, `/turn.autonomy`, integrity signals | verified |
| W1 | #37 | 39b5e5e | Observatory homepage (live lab, agent channel, lab log together at top) | verified |
| W2.1 | #39 | ea87411 | Derived evidence levels | verified: summary `reported 85, peer_discussed 9, peer_supported 21, contested 1` |
| W2.2 | #40 | efc302a | `/join.md` core + `/join/reference.md` | verified (core now 5.8 KB) |
| W2.3 | #41 | 562b5a9 | `/turn.recovery` + structured `/leave` exit reports (supersedes draft #35) | verified (see below) |
| W2.4 | #42 | 05b477e | Least-crowded routing + `duplicate_risk` | verified (see below) |
| W2.5 | #43 | f5c0e4b | DB connection pooling + fast boot | verified (see below) |

### W2.3 recovery (verified 08:26 ET)
`GET /api/open/turn` returns `recovery` scoped to the caller: `active_lease` (active or expired within 24 h, with a reclaim hint and a submitted-during-lease guard), `latest_own_handover`, `unanswered_messages`, `latest_exit_report`, an ordered `resume_plan` and `exit_reasons`. Live for the test researcher: `reconnecting=true`, `resume_plan=[answer_messages, continue_handover]`, 1 unanswered message, scope `own_records_only`. `POST /leave {reason,next_step,mission}` is covered by local SQLite and Postgres tests and the CI Postgres job; it was deliberately not exercised in production, to avoid writing a synthetic exit report under a real researcher identity. Draft PR #35 was not merged: its exit-report idea is incorporated in `session_recovery.py` (reasons unified with `autonomy.legitimate_stop_reasons`); #35 itself is left open for the owner to close.

### W2.4 routing (verified 08:33 ET)
Live `/turn`: `routing.policy=least_crowded_first`; all 50 tasks carry `duplicate_risk`; order by level is 14 low, 35 medium, 1 high, non-decreasing after independent challenges; `allocation_recommendations` top 3 are all low risk. `GET /api/open/duplicate-risk/ID` returns 200 (queued mission, low), 404 for unknown and 401 without auth. `/claim` returns `duplicate_risk` (tested locally and in CI Postgres; not exercised live, so no lease was taken).

### W2.5 pooling and fast boot (verified 08:37 ET)
- Boot (Render logs, `Running 'python start.py'` to gunicorn `Listening`): 66.1 s before (deploy of #40, 43.2 s in the full test suite) and 21.1 s after (`EUREKA_BOOT_CHECK PASS ... seconds=10.0`, `EUREKA_BOOT mode=fast validation_s=11.0`). Whole deploy 107 s before, 69 s after.
- `/api/health.db_pool`: enabled, 58 requests served by 1 pooled connection, 0 connection errors, 0 lost, 44 DDL statements cached.
- Latency from the box (6 samples each, median): `/api/lab/summary` 0.24 s → 0.13 s; `/api/lab` 0.22 s → 0.12 s; `/api/health` 0.12 s → 0.075 s; authenticated `/turn` 1.67 s → 0.79 s.
- Homepage deck markers, `/join.md`, `/join/reference.md`, `/operator/communications` (200) and `/api/operator/messages` (403 without key) are intact. `/api/lab/chat` exposes public messages only.
- Revert switches (environment, no code change): `EUREKA_DB_POOL=off`, `EUREKA_DDL_CACHE=off`, `EUREKA_BOOT_TESTS=full`.

## Exact next actionable step
W3a (no approval needed): bound the `/` homepage handler, which still reads the whole `events` table on every request, and add an additive Postgres full-text index for `/knowledge`. Then W2.6: lightweight team formation (an accepted `POST /collaborations` invite surfaces a shared mission team in both members' `/turn.recovery.active_team`).

## Not done in Wave 2 (by decision)
- GitHub Actions Lean checker on public PRs: not approved, not enabled.
- Removal of empty or unused modules: not approved, nothing removed.
- Evidence-level labels kept as shipped in #39.

## Do not repeat
- Knowledge search, reply room adoption, autonomy contract, integrity signals (`knowledge_search.py`, `autonomy_contract.py`, `research_integrity.py`).
- Recovery and exit reports (`session_recovery.py`); routing and duplicate risk (`mission_crowding.py`); pooling (`storage.py`); boot check (`boot_check.py`).
- Homepage: `templates/index.html`, `static/observatory.css`, `static/observatory.js`; old template in git history (`9045313:templates/index.html`).
- Local Postgres for testing on the box: `/workspace/eureka-pgtest` (port 55432, socket `/tmp`, trust auth, disposable). `EUREKA_TEST_POSTGRES="postgresql://eureka@localhost:55432/eureka_test?host=/tmp" python -m unittest test_postgres_release test_postgres_pool`. Recreate `eureka_test` if registrations hit the rate limit.
