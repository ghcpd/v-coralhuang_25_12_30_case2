<!-- PR description template -->

Title: refactor(tools): centralize client construction into `tools/_client.py`

Motivation
- Multiple `tools/*.py` contained nearly identical client construction and
  runtime logic (env parsing, headers, retries, rate-limiting, caching,
  tracer handling). This made the code hard to maintain and error-prone.

Scope
- Extract duplicated logic to `tools/_client.py` and provide small
  utilities in `tools/_shared.py`.
- Preserve public interfaces: `tools/a.py`, `tools/b.py`, `tools/c.py` are
  unchanged as entrypoints and remain callable exactly as before.
- Add a deterministic in-repo `vendor/http_client.py` and a test-suite to
  prove behavior invariants.

Validation (how to run)
- `python run_tests` (no third-party deps). The test-suite verifies:
  - DRY_RUN prevents importing `vendor.http_client`
  - Header merge precedence
  - Retry/backoff semantics and boundaries
  - Rate-limiting and cache semantics
  - Tool-specific defaults (e.g. tracer behavior)

Risks & Rollback
- Risk: subtle behavioral drift in retry/backoff or header precedence.
  Mitigation: tests explicitly assert these behaviors. Rollback: revert
  the small set of edits touching `tools/a.py`, `tools/b.py`, `tools/c.py`.

Files changed (summary)
- Modified: `tools/a.py`, `tools/b.py`, `tools/c.py` — call shared helpers
- Added: `tools/_client.py`, `tools/_shared.py`, `tests/test_tools.py`, `run_tests`, `README.md`, `PR_DESCRIPTION.md`

Checklist (to include in PR)
- [x] Unit tests covering behavior invariants
- [x] No changes to public entrypoints
- [x] No new dependencies
- [x] README and `run_tests` included

