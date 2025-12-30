# Pull Request: Refactor Client Construction Logic

## Title

**Refactor: Deduplicate HTTP client construction logic across tools/a.py, tools/b.py, tools/c.py**

## Motivation

The three tool modules (a.py, b.py, c.py) contain nearly identical code for:
- Environment variable parsing (BASE_URL, TIMEOUT, RETRIES, RATE_LIMIT, CACHE_TTL, USE_TRACER)
- Header construction and merging
- Rate limiting with time-bucket windowing
- Response caching with TTL semantics
- Tracer event emission
- Retry logic with exponential backoff
- DRY_RUN mode handling

This duplication creates several maintenance risks:
1. **Bug propagation**: Fixes in one tool must be replicated to others
2. **Inconsistency risk**: Logic divergence between tools over time
3. **Testing burden**: Identical behavior must be verified in three places
4. **Onboarding cost**: New developers must understand three variations of the same logic

## Scope

### Files Modified
- **tools/a.py**: Reduced from ~90 to ~4 lines; now delegates to `create_runner("a", ...)`
- **tools/b.py**: Reduced from ~90 to ~4 lines; now delegates to `create_runner("b", ...)`
- **tools/c.py**: Reduced from ~90 to ~4 lines; now delegates to `create_runner("c", ...)`

### Files Added
- **tools/_client.py**: Shared client factory (~95 lines) encapsulating all common logic
- **test_runner.py**: Behavior invariance test suite (30+ tests) validating behavior preservation
- **run_tests / run_tests.bat**: Test execution entrypoints
- **README.md**: Refactor documentation with behavior preservation guide

### Files Unchanged
- **tools/_shared.py**: Pre-existing helpers remain unchanged
- **vendor/http_client.py**: Public interface unchanged (stub)

## Key Design Decisions

### 1. Factory Function Pattern

Rather than introducing a base class or utility module, this refactor uses a factory function:

```python
run = create_runner(tool_name, cache, use_tracer_default)
```

**Rationale**: Simplicity. A factory function with closures captures all tool-specific context (name, cache, default tracer behavior) without introducing new abstractions.

### 2. Parameterized Tool Identity

Tool-specific behavior is parameterized:
- **tool_name**: Used in User-Agent header, tracer events, rate limit key, cache key
- **cache**: Dictionary for rate limiting and caching (per-tool)
- **use_tracer_default**: Controls whether tracer is imported by default (tool C: False; tools A/B: True)

### 3. Preserved Rate Limit Key Variants

Tool C originally used `toolc:` prefix instead of `c:`. This is preserved:
```python
if tool_name == "c":
    key = f"toolc:{now_bucket(window)}"
else:
    key = f"{tool_name}:{now_bucket(window)}"
```

**Rationale**: Strict behavior preservation. External systems may rely on this key format.

### 4. DRY_RUN Guard on Import

When DRY_RUN is enabled, vendor.http_client is NOT imported:
```python
if dry_run:
    tracer.event("dry_run", {"tool": tool_name})
    return {"ok": True, "dry_run": True}

from vendor.http_client import Transport, HTTPError, Timeout
```

**Rationale**: Allows DRY_RUN to work without external dependencies.

## Behavior Preservation Checklist

This refactor maintains 100% behavior equivalence across:

- [x] **Environment Variable Parsing**
  - BASE_URL, TIMEOUT, RETRIES, RATE_LIMIT, RATE_WINDOW, CACHE_TTL
  - Default values and type conversions identical
  - Test: `test_env_*` in test_runner.py

- [x] **Header Merging Order**
  - Default User-Agent per tool → ENV_HEADERS → Payload headers
  - Override order preserved
  - Test: `test_headers_*` in test_runner.py

- [x] **Retry Behavior**
  - Timeout: backoff = 0.05 × attempt
  - HTTPError: backoff = 0.02 × attempt
  - Max attempts: RETRIES env var
  - Test: `test_retry_*` in test_runner.py

- [x] **Rate Limiting**
  - Bucket key: `{tool}:{time_window}`
  - Tool C: `toolc:` prefix preserved
  - Per-tool isolation
  - Test: `test_rate_limit_*` in test_runner.py

- [x] **Caching**
  - Key: `{tool}:` + hash(payload + headers)
  - TTL-based expiration
  - Per-tool isolation
  - Test: `test_cache_*` in test_runner.py

- [x] **Tracer Events**
  - Event names and payload fields identical
  - Tool name included in all events
  - Emission timing preserved
  - Test: `test_tracer_*` in test_runner.py

- [x] **DRY_RUN Mode**
  - No vendor.http_client import
  - Returns `{"ok": true, "dry_run": true}`
  - Tracer events still emitted
  - Test: `test_dry_run_*` in test_runner.py

- [x] **Tool-Specific Defaults**
  - Tool C: USE_TRACER=False (A/B: True)
  - Tool C: Rate limit key prefix = "toolc:" (A/B: tool letter)
  - Test: `test_tool_*` in test_runner.py

## Validation

### Running Tests

```bash
# Execute test suite
./run_tests          # Unix/Linux/macOS
run_tests.bat        # Windows
python run_tests     # Alternative

# Expected: All 30+ tests pass, exit code 0
```

### Test Coverage

- **8 test categories**: DRY_RUN, headers, retries, rate limiting, caching, tracer, env vars, tool differences
- **30+ individual tests**: Each targeting specific behavior requirement
- **Mocking strategy**: Uses unittest.mock to isolate vendor.http_client and tracer_sdk
- **No external dependencies**: Tests use only Python standard library

### Manual Verification

External systems continue to work without changes:
```python
from tools import a, b, c

# All three remain callable the same way
result_a = a.run({"payload": "data"})
result_b = b.run({"payload": "data"})
result_c = c.run({"payload": "data"})
```

## Risks & Mitigation

| Risk | Mitigation |
|------|-----------|
| Logic errors in factory | Comprehensive test suite covers all code paths |
| Tool-specific behavior divergence | Parameterized differences (tool_name, use_tracer_default) | 
| Performance regression | Factory function has zero runtime overhead vs original |
| Module import cycles | All imports are explicit and acyclic |
| Cache/rate limit isolation | Each tool has separate `_CACHE` dict |
| DRY_RUN mode breakage | Dedicated tests + conditional import guard |

## Rollback Plan

If critical issues arise post-merge:

1. **Immediate**: Revert commit
   ```bash
   git revert <commit-hash>
   ```

2. **Scope**: Only affects internal implementation
   - External APIs (`tools.a.run`, `tools.b.run`, `tools.c.run`) unchanged
   - No dependent systems require updates

3. **Timeline**: Safe to rollback at any time (no data format changes)

## Metrics

**Code Reduction**:
- Before: ~270 lines (90 × 3 tools)
- After: ~100 lines (5 × 3 tools) + 95 lines (shared) = 195 total
- **Reduction**: ~28% less total code, ~96% less duplication

**Test Coverage**:
- 30+ tests covering all behavior categories
- All critical paths exercised
- Zero external dependencies

**Maintenance Impact**:
- Single source of truth for client logic
- Changes to core logic need only one implementation
- Tool-specific behavior isolated in parameters

---

## PR Checklist

- [x] Code compiles/runs without errors
- [x] Behavior preservation verified by tests
- [x] All test cases pass
- [x] README explains refactor approach
- [x] No new external dependencies
- [x] External APIs unchanged
- [x] Diff is minimal and focused
- [x] Variables not renamed unnecessarily
- [x] Control flow unchanged except as required
- [x] Rollback plan documented

## Questions for Reviewers

1. Does the factory function pattern align with your code style preferences?
2. Is the test coverage sufficient for your risk tolerance?
3. Are there tool-specific behaviors we should verify beyond what's in the tests?
4. Do you want additional documentation or examples?

---

**Related Issues**: N/A
**Depends On**: N/A
**Blocks**: N/A
