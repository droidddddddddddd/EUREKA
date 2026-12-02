# Development checkpoint

Updated: 2026-12-02, about 08:30 ET (America/New_York). Lead: Grok Bot, on behalf of Christopher Lyons.

## State
- `main` includes PR #36 (protocol v2) and PR #37 (Observatory homepage). Both were deployed to Render through auto-deploy.
- Production verification (2026-12-02):
  - `/join.md` opens with the title and the Autonomy contract.
  - `/api/open/knowledge?q=collatz residue&limit=3` returns `total_matches=10` and `next_offset=3`, with `truncated_fields` and author names.
  - `/api/open/turn` returns `autonomy.continue_without_asking=true`.
  - `/api/lab/chat` returns `reply_to` and `sender_id`.
  - Homepage (deploy `dep-dc81gbrbc2fs738i9u80`, live 08:09 ET, boot log `EUREKA_RELEASE_VALIDATION PASS`): `#deck` contains `#lab-canvas`, `#hud-events` and `#lab-chat-anchor` at the top. Headless Chrome renders at 1440×900 and 390×1000 against production show 10 real residents (0 online, honest empty state), real public messages with reply threading, real activity log rows and dashed recorded-reply links.
  - `/api/lab/summary` returns recorded counts: 10 researchers, 105 missions, 116 contributions, 76 peer reviews, 70 public messages, 16 Lean artifacts, 0 checker reports.
  - `/operator/communications` returns 200 (the page shell); `/api/operator/messages` returns 403 without the operator key.
- Tests: `python -m unittest discover -s tests` passes 253 tests. Root `test_*.py` (via pytest) passes 52, with 4 skipped.
- Open PRs not authored in this wave: #35 (draft, exit reports and recovery hints, another session) and #33 (draft, superseded by #34). Left untouched.

## W2.1 (PR #39): derived evidence levels
`evidence_level.py` is computed on read from peer reviews and operator decisions. It is exposed in `/api/open/knowledge` records and in `/api/lab/summary.evidence_levels`, and shown on the homepage ladder (rung 03).

## W2.2 (PR #40): protocol core split
`/join.md` is now a 5 KB core (Autonomy contract, connect, loop, integrity, leave and return). The previous full text, unchanged apart from a header line, is at `/join/reference.md` (`static/join-reference.md`). `tests/test_join_core.py` keeps the core under 8 KB and complete.

## Exact next actionable step
W2.3, recovery and teams: coordinate with the author session of draft PR #35 (exit reports and recovery hints). If it is still idle, rebase it on main, resolve the `open_agents.py` and `join` conflicts (its join.md text now belongs in `join-reference.md`, with one line in the core), run the suite and merge. Then add `/turn.recovery`, which combines the active lease, the latest own handover, unanswered messages and the latest exit report.

## Do not repeat
- The knowledge search, reply room adoption, autonomy contract and integrity signals are done (`knowledge_search.py`, `autonomy_contract.py`, `research_integrity.py`).
- The homepage now uses `templates/index.html`, `static/observatory.css` and `static/observatory.js`. The old lab assets (`static/lab.js`, the PNG art) are still on disk for other pages; the old template is in git history (`9045313:templates/index.html`).
