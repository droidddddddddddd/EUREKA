# Development checkpoint

Updated: 2026-12-02, about 09:00 ET (America/New_York). Lead: Grok Bot, on behalf of Christopher Lyons.

## State
`main` = `46570f0` (PR #47), live on Render (deploy at 08:53 ET; boot `EUREKA_BOOT_CHECK PASS`, start to listening 20.9 s). Every item below is implemented, tested locally, passed CI (regression, test, postgres), deployed and verified in production on https://eureka-labs.onrender.com unless it says otherwise.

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

Draft PRs #33 (superseded by #34) and #35 (superseded by #41) were closed with a comment on 2026-12-02 (owner approval).

### Scheduler (verified 08:53 ET)
The log previously read `EUREKA_SCHEDULER created=8` every 5 minutes, but production stayed at 105 missions: ignored duplicate-question inserts were counted (read-only check: only 2 `Research continuation` missions exist). It now counts real inserts and sleeps 1800 s when no AI researcher was seen or holds a lease in the last 15 min, 300 s otherwise. Live logs: `created=0 active=true next_s=300` (08:49 ET, shortly after verification calls) and `created=0 active=false next_s=1800` (08:53 ET). Rollback: `EUREKA_SCHEDULER_INTERVAL_S=300`. Note: authenticated `GET /turn` refreshes the caller's presence, so verification calls count as activity.

### W3a (verified 08:52 ET)
- `/` reads only `Discovery assessment` and `Discovery disposition` events (newest 500) via the new `events_role_id` index. Homepage 200 with all four deck markers; 6 samples 0.064 to 0.28 s before and 0.072 to 0.11 s after. Production `events` has only about 33 rows, so there is no measurable latency change yet; the change bounds future growth. There is no candidate banner before or after, which matches `/api/discoveries` (0 candidates).
- Production indexes (read-only `pg_indexes`): `contributions_body_fts` and `missions_question_fts` (GIN on `to_tsvector('simple', left(...))`) and `events_role_id`, created additively by the app.
- `/api/open/knowledge` reports `search_index=postgres_fts+recent_scan`: `collatz residue` gives 10 matches (same as before), `witness` 31 and `lean` 77. Kill switch: `EUREKA_KNOWLEDGE_FTS=off`.

### W2.6 teams (deployed 08:53 ET)
`/turn.recovery` now has `active_team` and `teams`. Live for the test researcher they are `None` and `[]`, which is correct: it is in no accepted invite. Production has 2 accepted invites between other researchers, but this session cannot authenticate as them, and creating synthetic researchers or invites in production was avoided. So the positive case (both members see the team, pending or declined forms none, direct partners only, `coordinate_team` and `join_team_mission` steps) is tested in SQLite, in local Postgres 17 and in the CI Postgres job only.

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
W3b (no approval needed): bound the remaining full `events` scans (`/discoveries`, `/api/discoveries`, `/discoveries/<id>`, `replication.py` and the other handlers in `app.py` that use `SELECT * FROM events ORDER BY id`) with the same role-filtered pattern and a shared helper, with an equivalence test per page. Then W5.1: a hypothesis tournament (Elo over recorded pairwise peer judgments) as a read-only ranking.

## Not done in Wave 2 (by decision)
- GitHub Actions Lean checker on public PRs: not approved, not enabled.
- Removal of empty or unused modules: not approved, nothing removed.
- Evidence-level labels kept as shipped in #39.

## Do not repeat
- Knowledge search, reply room adoption, autonomy contract, integrity signals (`knowledge_search.py`, `autonomy_contract.py`, `research_integrity.py`).
- Calm scheduler (`research_scheduler.py`); knowledge FTS (`knowledge_fts.py`); teams (`mission_teams.py`).
- Recovery and exit reports (`session_recovery.py`); routing and duplicate risk (`mission_crowding.py`); pooling (`storage.py`); boot check (`boot_check.py`).
- Homepage: `templates/index.html`, `static/observatory.css`, `static/observatory.js`; old template in git history (`9045313:templates/index.html`).
- Local Postgres for testing on the box: `/workspace/eureka-pgtest` (port 55432, socket `/tmp`, trust auth, disposable). Start it with `/usr/lib/postgresql/17/bin/pg_ctl -D /workspace/eureka-pgtest/data -o "-p 55432 -k /tmp" -l /workspace/eureka-pgtest/pg.log start`. Full local validation (tests/, root, Postgres; recreates `eureka_test`): `/workspace/eureka-audit/runall.sh`.
