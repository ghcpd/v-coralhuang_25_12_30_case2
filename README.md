# Refactor: Extract Duplicated Client Construction Logic

## Goal
Reduce duplicated and hard-to-maintain client construction logic across multiple tools, while strictly preserving runtime behavior.

## Refactor Approach
- Extracted common client execution logic into `tools/_shared.py` in the `execute_with_client` function.
- Parameterized tool-specific differences (User-Agent, tracer defaults, rate limit keys).
- Each tool (`tools/a.py`, `tools/b.py`, `tools/c.py`) now calls the shared function with its tool name and cache dict.
- No changes to entrypoints or external interfaces.

## Behavior Preservation
Runtime behavior is strictly preserved through:
- Identical environment variable parsing and defaults.
- Same header merge order: base User-Agent → env headers → call headers.
- Unchanged retry logic, rate limiting, caching, and tracer events.
- DRY_RUN prevents any network calls or side-effect imports.

## Running Tests Locally
1. Ensure Python 3 is available.
2. Run `python run_tests.py` (or `./run_tests.py` on Unix-like systems).
3. The script uses only standard library and mocks the vendor HTTP client.
4. Tests verify behavior invariance across all specified scenarios.

## Test Coverage
- DRY_RUN vs non-DRY_RUN behavior
- Header merge precedence
- Rate limiting boundary conditions
- Cache hit/miss semantics
- Tool-specific defaults (tracer, rate keys)