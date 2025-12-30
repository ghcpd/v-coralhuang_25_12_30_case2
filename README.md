# Refactor: extract shared client logic

Goal
- Reduce duplicated client construction and retry logic across `tools/a.py`, `tools/b.py`, and `tools/c.py` while strictly preserving runtime behaviour.

What changed
- Added `tools/_client.py` with shared helpers used by each tool.
- Implemented missing `tools/_shared.py` utilities used across tools.
- Kept public entrypoints `tools/a.py`, `tools/b.py`, `tools/c.py` unchanged (same `run(payload)` signature and behaviour).
- Added a small `vendor.http_client` test stub and comprehensive unit tests.

Behavior-preservation guarantees
- Environment parsing, header-merge precedence, tracer event names/payloads, retry/backoff timing, rate-limit keys/windowing, cache key and TTL semantics, and DRY_RUN semantics are preserved.
- `vendor.http_client` is imported only on non-DRY_RUN paths (preserved).

Running the verification
- No third-party dependencies; tests rely only on the Python standard library.
- Run all checks with:

  python run_tests

Files added/modified (high level)
- Added: `tools/_client.py`, `tools/_shared.py`, `tests/test_tools.py`, `README.md`, `run_tests`
- Modified: `tools/a.py`, `tools/b.py`, `tools/c.py`, `vendor/http_client.py`

Design notes
- Shared helpers compute environment-derived values and perform the network retry loop while keeping the `vendor.http_client` import lazy.
- Per-tool module-level `_CACHE` dictionaries remain in each tool to preserve isolation and existing cache keys.

Contact
- GitHub Copilot
