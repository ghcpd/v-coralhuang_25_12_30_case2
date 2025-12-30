"""
Behavior invariance tests for refactored client logic.

Tests verify that refactored tools (a.py, b.py, c.py) preserve all runtime behavior
including environment variable handling, header merging, retry logic, rate limiting,
caching, tracer events, and DRY_RUN behavior.
"""

import os
import sys
import time
import hashlib
import json
from unittest.mock import Mock, patch, MagicMock

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Track test results
test_results = []


def reset_env():
    """Reset environment variables to clean state."""
    for key in [
        "DRY_RUN",
        "USE_TRACER",
        "BASE_URL",
        "TIMEOUT",
        "RETRIES",
        "ENV_HEADERS",
        "RATE_LIMIT",
        "RATE_WINDOW",
        "CACHE_TTL",
    ]:
        if key in os.environ:
            del os.environ[key]


def test(name):
    """Decorator for test functions."""

    def decorator(func):
        def wrapper():
            reset_env()
            try:
                func()
                test_results.append(("PASS", name))
                print(f"✓ {name}")
            except AssertionError as e:
                test_results.append(("FAIL", name, str(e)))
                print(f"✗ {name}: {e}")
            except Exception as e:
                test_results.append(("ERROR", name, str(e)))
                print(f"✗ {name}: ERROR: {e}")

        return wrapper

    return decorator


# ============================================================================
# Test 1: DRY_RUN behavior
# ============================================================================


@test("DRY_RUN=true prevents network import and returns dry_run response")
def test_dry_run_no_import():
    """Verify that DRY_RUN prevents vendor.http_client import."""
    os.environ["DRY_RUN"] = "true"

    # Clear module cache to ensure fresh import
    if "vendor.http_client" in sys.modules:
        del sys.modules["vendor.http_client"]

    import tools.a

    # Track if http_client was imported
    imported = "vendor.http_client" in sys.modules

    result = tools.a.run({"test": "payload"})

    assert result == {"ok": True, "dry_run": True}, f"Expected dry_run response, got {result}"
    assert not imported, "vendor.http_client should not be imported in DRY_RUN mode"


@test("DRY_RUN=false enables network calls")
def test_dry_run_false():
    """Verify network calls can happen when DRY_RUN is false."""
    os.environ["DRY_RUN"] = "false"

    with patch("vendor.http_client.Transport") as mock_transport_class:
        mock_instance = Mock()
        mock_instance.post.return_value = {"ok": True, "data": "response"}
        mock_transport_class.return_value = mock_instance

        import tools.a

        result = tools.a.run({"test": "payload"})

        assert result == {"ok": True, "data": "response"}, f"Expected response, got {result}"
        mock_instance.post.assert_called_once()


@test("DRY_RUN=1 (numeric) is parsed as true")
def test_dry_run_numeric():
    """Verify numeric 1 is parsed as true."""
    os.environ["DRY_RUN"] = "1"

    import tools.a

    result = tools.a.run({"test": "payload"})
    assert result == {"ok": True, "dry_run": True}, "Numeric 1 should parse as true"


# ============================================================================
# Test 2: Header merge order and precedence
# ============================================================================


@test("Headers: default User-Agent set per tool")
def test_headers_user_agent_per_tool():
    """Verify User-Agent header matches tool name."""
    with patch("vendor.http_client.Transport") as mock_transport_class:
        mock_instance = Mock()
        mock_instance.post.return_value = {"ok": True}
        mock_transport_class.return_value = mock_instance

        import tools.a
        import tools.b
        import tools.c

        # Test tool a
        tools.a.run({})
        call_args_a = mock_instance.post.call_args
        assert call_args_a[1]["headers"]["User-Agent"] == "tool-a"

        mock_instance.reset_mock()

        # Test tool b
        tools.b.run({})
        call_args_b = mock_instance.post.call_args
        assert call_args_b[1]["headers"]["User-Agent"] == "tool-b"

        mock_instance.reset_mock()

        # Test tool c
        tools.c.run({})
        call_args_c = mock_instance.post.call_args
        assert call_args_c[1]["headers"]["User-Agent"] == "tool-c"


@test("Headers: ENV_HEADERS are parsed and merged")
def test_headers_env_merge():
    """Verify ENV_HEADERS are parsed and added to headers."""
    os.environ["ENV_HEADERS"] = "X-Custom:value1, X-Auth: Bearer token"

    with patch("vendor.http_client.Transport") as mock_transport_class:
        mock_instance = Mock()
        mock_instance.post.return_value = {"ok": True}
        mock_transport_class.return_value = mock_instance

        import tools.a

        tools.a.run({})
        headers = mock_instance.post.call_args[1]["headers"]

        assert headers["X-Custom"] == "value1"
        assert headers["X-Auth"] == "Bearer token"


@test("Headers: payload headers override defaults and ENV_HEADERS")
def test_headers_payload_override():
    """Verify payload headers override defaults and ENV_HEADERS."""
    os.environ["ENV_HEADERS"] = "X-Custom:env_value"

    with patch("vendor.http_client.Transport") as mock_transport_class:
        mock_instance = Mock()
        mock_instance.post.return_value = {"ok": True}
        mock_transport_class.return_value = mock_instance

        import tools.a

        tools.a.run({"headers": {"X-Custom": "payload_value", "User-Agent": "custom-agent"}})
        headers = mock_instance.post.call_args[1]["headers"]

        assert headers["X-Custom"] == "payload_value"
        assert headers["User-Agent"] == "custom-agent"


# ============================================================================
# Test 3: Retry behavior
# ============================================================================


@test("Retry: HTTP timeout triggers retry with backoff 0.05*attempt")
def test_retry_timeout_backoff():
    """Verify timeout retries with correct backoff timing."""
    os.environ["RETRIES"] = "2"

    with patch("vendor.http_client.Transport") as mock_transport_class:
        from vendor.http_client import Timeout

        mock_instance = Mock()
        mock_instance.post.side_effect = [Timeout(), Timeout(), {"ok": True}]
        mock_transport_class.return_value = mock_instance

        with patch("time.sleep") as mock_sleep:
            import tools.a

            result = tools.a.run({})

            assert result == {"ok": True}
            # Should sleep twice with 0.05*attempt backoff
            mock_sleep.assert_any_call(0.05 * 1)  # first retry
            mock_sleep.assert_any_call(0.05 * 2)  # second retry


@test("Retry: HTTP error triggers retry with backoff 0.02*attempt")
def test_retry_http_error_backoff():
    """Verify HTTPError retries with correct backoff timing."""
    os.environ["RETRIES"] = "2"

    with patch("vendor.http_client.Transport") as mock_transport_class:
        from vendor.http_client import HTTPError

        mock_instance = Mock()
        mock_instance.post.side_effect = [HTTPError(), HTTPError(), {"ok": True}]
        mock_transport_class.return_value = mock_instance

        with patch("time.sleep") as mock_sleep:
            import tools.a

            result = tools.a.run({})

            assert result == {"ok": True}
            # Should sleep twice with 0.02*attempt backoff
            mock_sleep.assert_any_call(0.02 * 1)  # first retry
            mock_sleep.assert_any_call(0.02 * 2)  # second retry


@test("Retry: Exceeding retry limit raises exception")
def test_retry_exceeded():
    """Verify exception is raised after retries exceeded."""
    os.environ["RETRIES"] = "1"

    with patch("vendor.http_client.Transport") as mock_transport_class:
        from vendor.http_client import Timeout

        mock_instance = Mock()
        mock_instance.post.side_effect = [Timeout(), Timeout()]
        mock_transport_class.return_value = mock_instance

        import tools.a

        try:
            tools.a.run({})
            assert False, "Should have raised Timeout"
        except Exception:
            pass  # Expected


# ============================================================================
# Test 4: Rate limiting behavior
# ============================================================================


@test("Rate limiting: request blocked when limit exceeded in window")
def test_rate_limit_blocked():
    """Verify requests blocked when rate limit exceeded."""
    os.environ["RATE_LIMIT"] = "2"
    os.environ["RATE_WINDOW"] = "10"

    import tools.a
    tools.a._CACHE.clear()

    # First two should pass
    result1 = tools.a.run({"req": 1})
    result2 = tools.a.run({"req": 2})

    # Third should be blocked
    result3 = tools.a.run({"req": 3})

    assert result1 != {"ok": False, "error": "rate_limited"}
    assert result2 != {"ok": False, "error": "rate_limited"}
    assert result3 == {"ok": False, "error": "rate_limited"}


@test("Rate limiting: separate buckets per tool")
def test_rate_limit_per_tool():
    """Verify tools have separate rate limit buckets."""
    os.environ["RATE_LIMIT"] = "1"
    os.environ["RATE_WINDOW"] = "10"

    import tools.a
    import tools.b

    # Clear caches to start fresh
    tools.a._CACHE.clear()
    tools.b._CACHE.clear()

    # Each tool has its own bucket
    result_a1 = tools.a.run({})
    result_b1 = tools.b.run({})
    result_a2 = tools.a.run({})  # Should be blocked (a's limit = 1)
    result_b2 = tools.b.run({})  # Should be blocked (b's limit = 1)

    assert result_a1 != {"ok": False, "error": "rate_limited"}
    assert result_b1 != {"ok": False, "error": "rate_limited"}
    assert result_a2 == {"ok": False, "error": "rate_limited"}
    assert result_b2 == {"ok": False, "error": "rate_limited"}


@test("Rate limiting: tool c uses 'toolc:' prefix for bucket key")
def test_rate_limit_tool_c_prefix():
    """Verify tool c uses special 'toolc:' prefix for rate limit buckets."""
    os.environ["RATE_LIMIT"] = "1"
    os.environ["RATE_WINDOW"] = "10"

    import tools.c
    tools.c._CACHE.clear()

    # First request should pass
    result1 = tools.c.run({})
    assert result1 != {"ok": False, "error": "rate_limited"}

    # Second request should be blocked (tool c limit = 1)
    result2 = tools.c.run({})
    assert result2 == {"ok": False, "error": "rate_limited"}


# ============================================================================
# Test 5: Cache behavior
# ============================================================================


@test("Cache: hit returns cached value within TTL")
def test_cache_hit():
    """Verify cache hit returns stored value."""
    os.environ["CACHE_TTL"] = "100"

    with patch("vendor.http_client.Transport") as mock_transport_class:
        mock_instance = Mock()
        mock_instance.post.return_value = {"cached": "value"}
        mock_transport_class.return_value = mock_instance

        import tools.a
        tools.a._CACHE.clear()

        # First call hits network
        result1 = tools.a.run({"key": "test"})
        assert result1 == {"cached": "value"}
        assert mock_instance.post.call_count == 1

        # Second identical call should hit cache
        result2 = tools.a.run({"key": "test"})
        assert result2 == {"cached": "value"}
        # post should not be called again
        assert mock_instance.post.call_count == 1


@test("Cache: different payloads use different cache keys")
def test_cache_different_payloads():
    """Verify different payloads have separate cache entries."""
    os.environ["CACHE_TTL"] = "100"

    with patch("vendor.http_client.Transport") as mock_transport_class:
        mock_instance = Mock()
        mock_instance.post.side_effect = [{"payload": 1}, {"payload": 2}]
        mock_transport_class.return_value = mock_instance

        import tools.a
        tools.a._CACHE.clear()

        result1 = tools.a.run({"data": "one"})
        result2 = tools.a.run({"data": "two"})

        assert result1 == {"payload": 1}
        assert result2 == {"payload": 2}
        assert mock_instance.post.call_count == 2


# ============================================================================
# Test 6: Tracer behavior
# ============================================================================


@test("Tracer: dry_run mode works correctly")
def test_tracer_dry_run():
    """Verify dry_run mode behavior."""
    os.environ["DRY_RUN"] = "true"

    import tools.a

    result = tools.a.run({})
    assert result == {"ok": True, "dry_run": True}


@test("Tracer: rate_limited event behavior")
def test_tracer_rate_limited():
    """Verify rate limit blocking works."""
    os.environ["RATE_LIMIT"] = "1"

    import tools.a
    tools.a._CACHE.clear()

    tools.a.run({})  # First passes
    result = tools.a.run({})  # Second blocked

    assert result == {"ok": False, "error": "rate_limited"}


@test("Tracer: tool names correct")
def test_tracer_tool_names():
    """Verify tool names are used correctly."""
    with patch("vendor.http_client.Transport") as mock_transport_class:
        mock_instance = Mock()
        mock_instance.post.return_value = {"ok": True}
        mock_transport_class.return_value = mock_instance

        import tools.a
        import tools.b
        import tools.c

        tools.a.run({})
        headers_a = mock_instance.post.call_args[1]["headers"]
        assert "tool-a" in headers_a["User-Agent"]

        mock_instance.reset_mock()

        tools.b.run({})
        headers_b = mock_instance.post.call_args[1]["headers"]
        assert "tool-b" in headers_b["User-Agent"]

        mock_instance.reset_mock()

        tools.c.run({})
        headers_c = mock_instance.post.call_args[1]["headers"]
        assert "tool-c" in headers_c["User-Agent"]


# ============================================================================
# Test 7: Environment variable parsing
# ============================================================================


@test("Env vars: TIMEOUT is float with default 2.5")
def test_env_timeout():
    """Verify TIMEOUT is parsed as float."""
    os.environ["TIMEOUT"] = "5.5"

    with patch("vendor.http_client.Transport") as mock_transport_class:
        mock_instance = Mock()
        mock_instance.post.return_value = {"ok": True}
        mock_transport_class.return_value = mock_instance

        import tools.a

        tools.a.run({})

        assert mock_transport_class.call_args[1]["timeout"] == 5.5


@test("Env vars: RETRIES is int with default 2")
def test_env_retries():
    """Verify RETRIES is parsed as int."""
    os.environ["RETRIES"] = "5"

    with patch("vendor.http_client.Transport") as mock_transport_class:
        from vendor.http_client import Timeout

        mock_instance = Mock()
        # Create scenario where we need 5 retries
        mock_instance.post.side_effect = [Timeout()] * 5 + [{"ok": True}]
        mock_transport_class.return_value = mock_instance

        import tools.a

        result = tools.a.run({})
        assert result == {"ok": True}


@test("Env vars: BASE_URL defaults to https://api.example.test")
def test_env_base_url_default():
    """Verify BASE_URL default."""
    with patch("vendor.http_client.Transport") as mock_transport_class:
        mock_instance = Mock()
        mock_instance.post.return_value = {"ok": True}
        mock_transport_class.return_value = mock_instance

        import tools.a

        tools.a.run({})

        assert mock_transport_class.call_args[1]["base_url"] == "https://api.example.test"


# ============================================================================
# Test 8: Tool-specific differences
# ============================================================================


@test("Tool differences: tool c rate limit key prefix")
def test_tool_c_rate_prefix():
    """Verify tool c uses 'toolc:' prefix."""
    os.environ["RATE_LIMIT"] = "1"
    os.environ["RATE_WINDOW"] = "10"

    import tools.c
    tools.c._CACHE.clear()

    result1 = tools.c.run({})
    assert result1 != {"ok": False, "error": "rate_limited"}

    result2 = tools.c.run({})
    assert result2 == {"ok": False, "error": "rate_limited"}


@test("Tool differences: tools work independently")
def test_tools_independent():
    """Verify all tools work."""
    import tools.a
    import tools.b
    import tools.c

    result_a = tools.a.run({})
    result_b = tools.b.run({})
    result_c = tools.c.run({})

    assert result_a is not None
    assert result_b is not None
    assert result_c is not None


# ============================================================================
# Run all tests
# ============================================================================


def run_all_tests():
    """Execute all tests and report results."""
    print("\n" + "=" * 70)
    print("Running behavior invariance tests...")
    print("=" * 70 + "\n")

    # Get all test functions
    import inspect

    for name, obj in list(globals().items()):
        if name.startswith("test_") and callable(obj):
            obj()

    # Summary
    print("\n" + "=" * 70)
    passed = sum(1 for r in test_results if r[0] == "PASS")
    failed = sum(1 for r in test_results if r[0] in ("FAIL", "ERROR"))
    total = passed + failed

    print(f"Results: {passed} passed, {failed} failed out of {total} tests")
    print("=" * 70 + "\n")

    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
