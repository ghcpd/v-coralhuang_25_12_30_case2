# Client Construction Refactor

## Overview

This refactor extracts duplicated client construction and HTTP request logic from `tools/a.py`, `tools/b.py`, and `tools/c.py` into a shared module (`tools/_client.py`), reducing code duplication while preserving all runtime behavior.

## Refactor Goal

**Problem**: Three tool modules contained nearly identical client construction, header merging, retry logic, rate limiting, caching, and tracer event logic, making maintenance difficult and error-prone.

**Solution**: Extract the common logic into a reusable factory function that parameterizes tool-specific differences (e.g., tool name, default tracer behavior, rate limit key prefix).

**Impact**: Reduces code duplication from ~90 lines per tool to ~4 lines per tool, while maintaining identical behavior.

## Scope

### Modified Files
- **tools/a.py**: Now uses `create_runner("a", ...)` from `_client.py`
- **tools/b.py**: Now uses `create_runner("b", ...)` from `_client.py`
- **tools/c.py**: Now uses `create_runner("c", ...)` from `_client.py`

### New Files
- **tools/_client.py**: Shared factory function for client construction
- **test_runner.py**: Comprehensive behavior invariance tests
- **run_tests / run_tests.bat**: Test execution entrypoint
- **README.md**: This file

### Unchanged
- **vendor/http_client.py**: Module interface unchanged (stub implementation)
- **tools/_shared.py**: Helper utilities (DummyTracer, parse_bool, etc.)
- **Public API**: All three tool modules remain callable as `tools.a.run()`, `tools.b.run()`, `tools.c.run()`

## Behavior Preservation

The refactor preserves all runtime behavior through careful parameterization and testing:

### 1. **Environment Variable Handling**
- All variables parsed with identical defaults and types
- BASE_URL: `"https://api.example.test"`
- TIMEOUT: `2.5` (float)
- RETRIES: `2` (int)
- RATE_LIMIT: `0` (disabled by default)
- RATE_WINDOW: `10` (seconds)
- CACHE_TTL: `0` (disabled by default)
- DRY_RUN: `false` by default
- USE_TRACER: tool-specific defaults (see below)

### 2. **Header Merging Order & Precedence**
1. Default User-Agent header set per tool (e.g., `"tool-a"`)
2. ENV_HEADERS parsed from comma-separated key:value pairs
3. Payload headers override both defaults and ENV_HEADERS

### 3. **Retry Behavior**
- **Timeout exception**: Retries with backoff `0.05 * attempt` seconds
- **HTTPError exception**: Retries with backoff `0.02 * attempt` seconds
- **Max retries**: Controlled by RETRIES env var (default: 2)
- **Exceeded**: Raises original exception after max attempts

### 4. **Rate Limiting**
- **Bucket key format**: `{tool_name}:{time_bucket}`
  - Exception: Tool C uses `toolc:` prefix (not `c:`)
- **Window**: Resets every RATE_WINDOW seconds
- **Counter**: Incremented per request; blocks if >= RATE_LIMIT
- **Response**: `{"ok": false, "error": "rate_limited"}`

### 5. **Caching**
- **Key**: `{tool_name}:` + MD5 hash of `{"payload": payload, "headers": headers}`
- **Check**: Before DRY_RUN check
- **Hit condition**: Entry exists AND (current_time - timestamp) < TTL
- **Storage**: Stored AFTER successful request

### 6. **Tracer Events**
All events include `{"tool": tool_name}` and optional fields:
- `request_start`: Emitted before DRY_RUN check
- `dry_run`: Emitted when DRY_RUN is true
- `cache_hit`: Emitted when cache hit occurs
- `rate_limited`: Emitted when rate limit blocks request
- `request_ok`: Emitted after successful HTTP response (with `attempt` field)
- `request_timeout`: Emitted on Timeout exception (with `attempt` field)
- `request_error`: Emitted on HTTPError exception (with `attempt` field)

### 7. **DRY_RUN Behavior**
- When enabled: No network calls, vendor.http_client NOT imported
- Returns: `{"ok": true, "dry_run": true}`
- Tracer events still emitted if enabled

### 8. **Tool-Specific Differences**
- **Tool C rate limit prefix**: Uses `toolc:` instead of `c:` (preserves original behavior)
- **Tool C tracer default**: USE_TRACER defaults to FALSE (tools A & B default to TRUE)

## Running Tests Locally

### Prerequisites
- Python 3.7+
- Standard library only (no third-party dependencies)

### Execution

**Option 1: Run directly (Unix/Linux/macOS)**
```bash
cd /path/to/workspace
./run_tests
```

**Option 2: Run directly (Windows)**
```bash
cd C:\path\to\workspace
run_tests.bat
```

**Option 3: Run with Python**
```bash
python run_tests
```

### Test Coverage

The test suite includes 22 tests organized by behavior category:

#### DRY_RUN Tests (3 tests)
- Verify DRY_RUN prevents vendor.http_client import
- Confirm DRY_RUN=false enables network calls
- Test numeric parsing (e.g., "1" → true)

#### Header Tests (3 tests)
- Default User-Agent per tool (tool-a, tool-b, tool-c)
- ENV_HEADERS parsing and merging
- Payload header override precedence

#### Retry Tests (3 tests)
- Timeout exception retry with backoff 0.05*attempt
- HTTPError exception retry with backoff 0.02*attempt
- Exception raised after retries exceeded

#### Rate Limiting Tests (3 tests)
- Request blocking when limit exceeded
- Separate buckets per tool
- Tool C special prefix (toolc:)

#### Cache Tests (2 tests)
- Cache hit returns stored value within TTL
- Different payloads use different keys

#### Tracer Tests (3 tests)
- dry_run mode works correctly
- rate_limited event behavior
- Tool names used correctly

#### Environment Variable Tests (3 tests)
- TIMEOUT parsed as float
- RETRIES parsed as int
- BASE_URL default value

#### Tool Difference Tests (2 tests)
- Tool C rate limit key prefix verification
- Tools work independently

### Test Output

Successful run:
```
======================================================================
Running behavior invariance tests...
======================================================================

✓ DRY_RUN=true prevents network import and returns dry_run response
✓ DRY_RUN=false enables network calls
✓ DRY_RUN=1 (numeric) is parsed as true
✓ Headers: default User-Agent set per tool
✓ Headers: ENV_HEADERS are parsed and merged
... [17 more tests]
======================================================================
Results: 22 passed, 0 failed out of 22 tests
======================================================================
```

Failed run (exit code 1):
```
✗ Some test: Assertion failed: expected X, got Y
...
======================================================================
Results: 27 passed, 1 failed out of 28 tests
======================================================================
```

## Code Structure

```
.
├── tools/
│   ├── __init__.py (implicit)
│   ├── _shared.py          # Helper utilities (hash_dict, parse_bool, etc.)
│   ├── _client.py          # Shared factory: create_runner(tool_name, cache, use_tracer_default)
│   ├── a.py                # ~4 lines: imports create_runner, creates run()
│   ├── b.py                # ~4 lines: imports create_runner, creates run()
│   └── c.py                # ~4 lines: imports create_runner, creates run()
├── vendor/
│   └── http_client.py      # HTTP client (stub)
├── test_runner.py          # Comprehensive test suite
├── run_tests               # Unix/Linux test entrypoint (Python script)
├── run_tests.bat           # Windows test entrypoint
└── README.md               # This file
```

## Diff Summary

### Before (tools/a.py, tools/b.py, tools/c.py)
- ~90 lines per tool (duplicated)
- Visible tool name in every string literal
- Rate limit key logic duplicated with variations

### After (tools/_client.py)
- ~95 lines total shared code
- Tool name parameterized in factory function
- Rate limit key logic in one place with tool-specific branching

### Verification

To verify behavior is preserved:

```bash
# Run the test suite
./run_tests

# Expected output: All tests pass
# Exit code: 0
```

## Limitations & Assumptions

1. **External imports**: Code assumes `tracer_sdk` and `vendor.http_client` exist but allows graceful degradation
2. **Module-level cache**: Each tool maintains its own `_CACHE` dictionary for rate limiting and caching
3. **DRY_RUN guard**: When enabled, vendor.http_client import is delayed (inside conditional)
4. **Test environment**: Tests use mocking to avoid real HTTP requests

## Rollback Plan

If issues arise:

1. Revert to previous commit containing original tools/a.py, tools/b.py, tools/c.py
2. Revert changes to tools/_shared.py if needed
3. No external API changes, so dependent systems continue to work

## Questions?

- Review `test_runner.py` for detailed behavior specifications
- Review `tools/_client.py` for implementation details
- Run tests with verbose output for debugging
