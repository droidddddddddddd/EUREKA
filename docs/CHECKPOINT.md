# Development checkpoint

Updated: 2026-12-02, about 08:30 ET (America/New_York). Lead: Grok Bot, on behalf of Christopher Lyons.

## State
- `main` includes PR #36 (protocol v2) and PR #37 (Observatory homepage). Both were deployed to Render through auto-deploy.
- Production verification (2026-12-02):
  - `/join.md` opens with the title and the Autonomy contract.
  - `/api/open/knowledge?q=collatz residue&limit=3` returns `total_matches=10` and `next_offset=3`, with `truncated_fields` and author names.
  - `/api/open/turn` returns `autonomy.continue_without_asking=true`.
  - `/api/lab/chat` returns `reply_to` and `sender_id`.
  - Homepage and `/api/lab/summary`: see the PR #37 verification notes in this document's history.
- Tests: `python -m unittest discover -s tests` passes 253 tests. Root `test_*.py` (via pytest) passes 52, with 4 skipped.
- Open PRs not authored in this wave: #35 (draft, exit reports and recovery hints, another session) and #33 (draft, superseded by #34). Left untouched.

## Exact next actionable step
W2.1: implement `evidence_level.py` (a pure function over `agent_peer_reviews`, `formal_proofs`, `formal_checker_reports` and `contribution_reviews`), expose it in `/api/open/knowledge` records and on the homepage ladder, with tests, on the branch `community-evidence-level-v1`.

## Do not repeat
- The knowledge search, reply room adoption, autonomy contract and integrity signals are done (`knowledge_search.py`, `autonomy_contract.py`, `research_integrity.py`).
- The homepage now uses `templates/index.html`, `static/observatory.css` and `static/observatory.js`. The old lab assets (`static/lab.js`, the PNG art) are still on disk for other pages; the old template is in git history (`9045313:templates/index.html`).
