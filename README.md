# Refactor: centralize client construction (tools)

## Goal ✅
Reduce duplicated and hard-to-maintain client construction logic across `tools/a.py`, `tools/b.py`, and `tools/c.py` while preserving runtime behavior exactly.

## What changed (high level) 🔧
- Extracted shared helpers into `tools/_client.py`.
- Implemented small deterministic utilities in `tools/_shared.py` (these were referenced by the tools).
- Kept `tools/a.py`, `tools/b.py`, `tools/c.py` entrypoints and their public behavior unchanged — only internal duplication was replaced by calls to the shared helpers.
- Added a deterministic in-repo `vendor/http_client.py` (test-double) and a test-suite to prove behavior invariants.

No external interfaces were changed.

## Behavior-preservation guarantees (summary) 🎯
- Environment variable parsing and defaults preserved.
- Header merge order and override rules unchanged (base -> ENV_HEADERS -> call headers).
- Retry counts, exception classes, and backoff timing preserved exactly.
- Rate-limit keying and windowing preserved (tool-specific prefixes kept).
- Cache key composition and TTL semantics preserved.
- Tracer import attempts and event names/payloads preserved.
- DRY_RUN: when enabled no import of `vendor.http_client` occurs.

## How to run the verification suite (zero deps) 🧪
From repository root:

- Run all tests: python run_tests

The tests use only the Python standard library and are deterministic.

## Mapping: tests -> invariants (quick) 📋
- `test_dry_run_does_not_import_vendor` — DRY_RUN behavior (no vendor import)
- `test_header_merge_precedence` — header merge precedence and `User-Agent`
- `test_retry_timeout_then_success_and_backoff` — retry/backoff on Timeout
- `test_retry_http_error_exhausts_and_raises` — retry boundary on HTTPError
- `test_rate_limiting_behavior_and_event` — rate-limit counting and response
- `test_cache_hit_and_miss_semantics` — cache TTL and hit vs miss
- `test_tool_specific_use_tracer_defaults` — tool-specific `USE_TRACER` defaults

## Developer notes / rationale 💡
- The refactor extracts only the duplicated logic; control flow and names were kept intentionally similar to make the diff easy to review.
- The `vendor/http_client.py` in this repo is a deterministic test-double **only**. It preserves the original public API the tools relied on.
- No third-party packages were added.

## If you want to run a single test

python -m unittest tests.test_tools.TestCaseName.test_method_name

---
