#!/usr/bin/env python3
import os
import sys
import json

def test_dry_run():
    print("Testing DRY_RUN behavior...")
    payload = {"test": "data"}
    for tool in ['a', 'b', 'c']:
        mod = __import__(f'tools.{tool}', fromlist=['run'])
        os.environ['DRY_RUN'] = 'true'
        result = mod.run(payload)
        expected = {"ok": True, "dry_run": True}
        if result != expected:
            print(f"FAIL: {tool} dry_run got {result}, expected {expected}")
            return False
        print(f"PASS: {tool} dry_run")
    return True

def test_non_dry_run():
    print("Testing non-DRY_RUN behavior...")
    payload = {"test": "data"}
    for tool in ['a', 'b', 'c']:
        mod = __import__(f'tools.{tool}', fromlist=['run'])
        os.environ['DRY_RUN'] = 'false'
        result = mod.run(payload)
        if not isinstance(result, dict) or 'result' not in result:
            print(f"FAIL: {tool} non-dry got {result}")
            return False
        if result['payload']['test'] != 'data':
            print(f"FAIL: {tool} payload not passed")
            return False
        if result['headers']['User-Agent'] != f'tool-{tool}':
            print(f"FAIL: {tool} user-agent wrong")
            return False
        print(f"PASS: {tool} non-dry")
    return True

def test_headers_merge():
    print("Testing header merge precedence...")
    payload = {"headers": {"X-Custom": "call"}}
    os.environ['ENV_HEADERS'] = 'X-Env:env_val,X-Custom:env_override'
    for tool in ['a', 'b', 'c']:
        mod = __import__(f'tools.{tool}', fromlist=['run'])
        result = mod.run(payload)
        headers = result['headers']
        if headers['User-Agent'] != f'tool-{tool}':
            print(f"FAIL: {tool} user-agent")
            return False
        if headers['X-Env'] != 'env_val':
            print(f"FAIL: {tool} env header")
            return False
        if headers['X-Custom'] != 'call':  # call overrides env
            print(f"FAIL: {tool} call header override")
            return False
        print(f"PASS: {tool} headers")
    return True

def test_rate_limit():
    print("Testing rate limiting...")
    payload = {"test": "rate"}
    os.environ['RATE_LIMIT'] = '1'
    os.environ['RATE_WINDOW'] = '1'
    mod = __import__('tools.a', fromlist=['run'])
    # First call should succeed
    result1 = mod.run(payload)
    if 'result' not in result1:
        print("FAIL: first rate limit call failed")
        return False
    # Second call should be rate limited
    result2 = mod.run(payload)
    if result2 != {"ok": False, "error": "rate_limited"}:
        print(f"FAIL: second rate limit got {result2}")
        return False
    print("PASS: rate limiting")
    return True

def test_cache():
    print("Testing caching...")
    payload = {"test": "cache"}
    os.environ['CACHE_TTL'] = '10'
    mod = __import__('tools.a', fromlist=['run'])
    # First call
    result1 = mod.run(payload)
    # Second call should hit cache
    result2 = mod.run(payload)
    if result1 != result2:
        print("FAIL: cache miss")
        return False
    print("PASS: caching")
    return True

def test_tool_defaults():
    print("Testing tool-specific defaults...")
    payload = {"test": "defaults"}
    os.environ['RATE_LIMIT'] = '1'
    os.environ['RATE_WINDOW'] = '1'
    mod = __import__('tools.c', fromlist=['run'])
    result1 = mod.run(payload)
    if 'result' not in result1:
        print("FAIL: c first call")
        return False
    result2 = mod.run(payload)
    if result2 != {"ok": False, "error": "rate_limited"}:
        print(f"FAIL: c rate key, got {result2}")
        return False
    print("PASS: tool defaults")
    return True

def main():
    # Clear env
    for key in ['DRY_RUN', 'USE_TRACER', 'BASE_URL', 'TIMEOUT', 'RETRIES', 'ENV_HEADERS', 'RATE_LIMIT', 'RATE_WINDOW', 'CACHE_TTL']:
        os.environ.pop(key, None)
    tests = [
        test_dry_run,
        test_non_dry_run,
        test_headers_merge,
        test_rate_limit,
        test_cache,
        test_tool_defaults,
    ]
    passed = 0
    for test in tests:
        if test():
            passed += 1
        else:
            break
    if passed == len(tests):
        print("All tests passed!")
        sys.exit(0)
    else:
        print(f"Tests failed: {passed}/{len(tests)}")
        sys.exit(1)

if __name__ == '__main__':
    main()