# PR Title

Refactor: Consolidate client construction logic into `tools/_client.py`

## Motivation
Reduce duplication across `tools/a.py`, `tools/b.py`, and `tools/c.py` to make maintenance easier while preserving exact runtime behavior.

## Scope
- Added `tools/_client.py` and `tools/_shared.py`.
- Modified `tools/a.py`, `tools/b.py`, `tools/c.py` to delegate to `run_tool` while preserving `run(payload)` interface and module `_CACHE`.
- Added `tests/test_invariants.py`, `run_tests` entrypoint, and `README.md` describing validation.

## Validation
Run `./run_tests` (or `run_tests.cmd` on Windows). Tests validate:
- DRY_RUN semantics
- Header merge precedence
- Retry behavior (boundary conditions)
- Rate limiting and cache behavior
- Tool-specific defaults

## Risks & Rollback Plan
Risk: subtle differences in environment parsing or header merge order could change runtime behavior.
Mitigation: exhaustive tests included; rollback is a simple revert of this commit if any invariants fail.

