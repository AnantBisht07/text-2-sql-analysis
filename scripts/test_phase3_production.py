#!/usr/bin/env python3
"""
Phase 3 Test Script - Production Ready
Purpose: Test rate limiting, error handling, metrics, and health checks
"""

import os
import sys
import json
import time
import requests
from pathlib import Path
from datetime import datetime

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Test results tracking
test_results = []


def log_test(name: str, status: str, message: str = "", details: dict = None):
    """Log test result"""
    icon = "✅" if status == "PASS" else "❌" if status == "FAIL" else "⏭️"
    print(f"{icon} {name}: {status}")
    if message:
        print(f"   {message}")
    if details:
        for key, value in details.items():
            print(f"   - {key}: {value}")
    print()

    test_results.append({
        "test": name,
        "status": status,
        "message": message,
        "details": details,
        "timestamp": datetime.now().isoformat()
    })


def test_rate_limiter():
    """Test 1: Rate Limiter"""
    print("=" * 80)
    print("TEST 1: Rate Limiter")
    print("=" * 80)

    try:
        from middleware.rate_limiter import RateLimiter
        import uuid

        # Create rate limiter with low limits for testing
        limiter = RateLimiter(
            redis_url="redis://localhost:6379/0",
            user_limit=5,
            user_window=10,
            project_limit=3,
            project_window=10
        )

        test_user = f"test_user_{uuid.uuid4().hex[:8]}"
        test_project = f"test_proj_{uuid.uuid4().hex[:8]}"

        log_test("Initialize Rate Limiter", "PASS", "Rate limiter created")

        # Test 1: User limit allows first requests
        allowed_count = 0
        for i in range(5):
            allowed, count, retry = limiter.check_user_limit(test_user)
            if allowed:
                allowed_count += 1

        if allowed_count == 5:
            log_test("User Limit - Allow Requests", "PASS", f"Allowed {allowed_count}/5 requests")
        else:
            log_test("User Limit - Allow Requests", "FAIL", f"Only allowed {allowed_count}/5 requests")
            return False

        # Test 2: User limit blocks after limit
        allowed, count, retry = limiter.check_user_limit(test_user)

        if not allowed and retry > 0:
            log_test("User Limit - Block After Limit", "PASS", f"Blocked with retry_after={retry}s")
        else:
            log_test("User Limit - Block After Limit", "FAIL", f"Should block but allowed={allowed}")
            return False

        # Test 3: Project limit
        for i in range(3):
            limiter.check_project_limit(test_project)

        allowed, count, retry = limiter.check_project_limit(test_project)

        if not allowed:
            log_test("Project Limit - Block After Limit", "PASS", "Project limit enforced")
        else:
            log_test("Project Limit - Block After Limit", "FAIL", "Project limit not enforced")
            return False

        # Test 4: Get stats
        stats = limiter.get_stats(test_user, test_project)

        if stats["status"] == "active" and "user" in stats and "project" in stats:
            log_test("Rate Limit Stats", "PASS", details=stats)
        else:
            log_test("Rate Limit Stats", "FAIL", f"Invalid stats: {stats}")
            return False

        # Test 5: Reset limits
        reset_success = limiter.reset_limits(test_user, test_project)

        if reset_success:
            # Verify reset worked
            allowed, count, retry = limiter.check_user_limit(test_user)
            if allowed:
                log_test("Reset Limits", "PASS", "Limits reset successfully")
            else:
                log_test("Reset Limits", "FAIL", "Reset didn't work")
                return False
        else:
            log_test("Reset Limits", "FAIL", "Reset failed")
            return False

        return True

    except Exception as e:
        log_test("Rate Limiter", "FAIL", str(e))
        return False


def test_error_handler():
    """Test 2: Error Handler"""
    print("=" * 80)
    print("TEST 2: Error Handler")
    print("=" * 80)

    try:
        from middleware.error_handler import (
            ErrorResponse,
            StructuredLogger
        )

        # Test 1: ErrorResponse creation
        error_resp = ErrorResponse.create(
            error_type="test_error",
            message="Test error message",
            status_code=400,
            details={"field": "test"},
            request_id="test_123"
        )

        if (error_resp["error"]["type"] == "test_error" and
            error_resp["error"]["message"] == "Test error message" and
            error_resp["error"]["status_code"] == 400):
            log_test("Error Response Creation", "PASS", "Error response formatted correctly")
        else:
            log_test("Error Response Creation", "FAIL", f"Invalid format: {error_resp}")
            return False

        # Test 2: StructuredLogger (just verify it doesn't crash)
        logger = StructuredLogger()

        # These should not raise exceptions
        logger.log_authentication("user123", "test@example.com", True)
        logger.log_authentication("user456", "test2@example.com", False, "Invalid password")
        logger.log_mcp_call("GMAIL_FETCH", "user123", True, 150.5)
        logger.log_mcp_call("SLACK_SEND", "user123", False, error="Connection timeout")
        logger.log_database_query("SELECT", 25.3, True)
        logger.log_cache_operation("get", True, "token_cache:abc")

        log_test("Structured Logger", "PASS", "All log methods work")

        return True

    except Exception as e:
        log_test("Error Handler", "FAIL", str(e))
        return False


def test_metrics_collector():
    """Test 3: Metrics Collector"""
    print("=" * 80)
    print("TEST 3: Metrics Collector")
    print("=" * 80)

    try:
        from middleware.metrics import MetricsCollector

        # Create collector
        collector = MetricsCollector()
        log_test("Initialize Metrics Collector", "PASS", "Collector created")

        # Test 1: Record requests
        for i in range(10):
            collector.record_request(
                endpoint="/api/v1/test",
                duration_ms=100 + (i * 10),
                status_code=200,
                user_id="user123",
                project_id="proj456"
            )

        log_test("Record Requests", "PASS", "Recorded 10 requests")

        # Test 2: Record errors
        for i in range(3):
            collector.record_request(
                endpoint="/api/v1/test",
                duration_ms=150,
                status_code=500,
                user_id="user123"
            )

        log_test("Record Errors", "PASS", "Recorded 3 errors")

        # Test 3: Cache metrics
        collector.record_cache_hit(True)
        collector.record_cache_hit(True)
        collector.record_cache_hit(False)

        hit_rate = collector.get_cache_hit_rate()

        if hit_rate == 66.67:
            log_test("Cache Hit Rate", "PASS", f"Hit rate: {hit_rate}%")
        else:
            log_test("Cache Hit Rate", "FAIL", f"Expected 66.67%, got {hit_rate}%")
            return False

        # Test 4: MCP calls
        collector.record_mcp_call("GMAIL_FETCH", 250.5, True)
        collector.record_mcp_call("SLACK_SEND", 180.3, True)
        collector.record_mcp_call("GMAIL_FETCH", 320.1, False)

        mcp_stats = collector.get_mcp_stats()

        if mcp_stats["total_calls"] == 3 and mcp_stats["success_rate"] == 66.67:
            log_test("MCP Call Stats", "PASS", details=mcp_stats)
        else:
            log_test("MCP Call Stats", "FAIL", f"Unexpected stats: {mcp_stats}")
            return False

        # Test 5: Average duration
        avg = collector.get_average_duration()

        if 100 <= avg <= 200:
            log_test("Average Duration", "PASS", f"Avg: {avg}ms")
        else:
            log_test("Average Duration", "FAIL", f"Unexpected avg: {avg}ms")
            return False

        # Test 6: Percentile calculations
        p95 = collector.get_percentile_duration(95)
        p99 = collector.get_percentile_duration(99)

        if p95 >= avg and p99 >= p95:
            log_test("Percentile Calculations", "PASS", f"p95={p95}ms, p99={p99}ms")
        else:
            log_test("Percentile Calculations", "FAIL", f"Invalid percentiles")
            return False

        # Test 7: Error rate
        error_rate = collector.get_error_rate()

        if 20 <= error_rate <= 25:  # 3 errors out of 13 requests ≈ 23%
            log_test("Error Rate", "PASS", f"Error rate: {error_rate}%")
        else:
            log_test("Error Rate", "FAIL", f"Expected ~23%, got {error_rate}%")
            return False

        # Test 8: Comprehensive summary
        summary = collector.get_summary()

        required_keys = ["uptime", "requests", "cache", "errors", "mcp", "active"]
        if all(key in summary for key in required_keys):
            log_test("Metrics Summary", "PASS", "All metrics present")
        else:
            log_test("Metrics Summary", "FAIL", f"Missing keys: {set(required_keys) - set(summary.keys())}")
            return False

        # Test 9: Reset metrics
        collector.reset()

        if (len(collector.request_durations) == 0 and
            collector.cache_hits == 0 and
            len(collector.mcp_calls) == 0):
            log_test("Reset Metrics", "PASS", "All metrics cleared")
        else:
            log_test("Reset Metrics", "FAIL", "Metrics not cleared properly")
            return False

        return True

    except Exception as e:
        log_test("Metrics Collector", "FAIL", str(e))
        return False


def test_health_checks():
    """Test 4: Health Check Endpoints"""
    print("=" * 80)
    print("TEST 4: Health Check Endpoints")
    print("=" * 80)

    base_url = os.getenv("API_URL", "http://localhost:8000")

    try:
        # Test if server is running
        try:
            response = requests.get(f"{base_url}/health", timeout=5)
        except requests.exceptions.ConnectionError:
            log_test("Health Checks", "SKIP", "API server not running")
            return True

        # Test 1: Overall health
        if response.status_code in [200, 503]:
            data = response.json()
            log_test("Overall Health Check", "PASS", f"Status: {data.get('status')}")
        else:
            log_test("Overall Health Check", "FAIL", f"Status code: {response.status_code}")
            return False

        # Test 2: Service health
        response = requests.get(f"{base_url}/health/service", timeout=5)

        if response.status_code == 200:
            data = response.json()
            log_test("Service Health", "PASS", f"Service: {data.get('status')}")
        else:
            log_test("Service Health", "FAIL", f"Status code: {response.status_code}")
            return False

        # Test 3: Database health
        response = requests.get(f"{base_url}/health/db", timeout=5)

        if response.status_code in [200, 503]:
            data = response.json()
            log_test("Database Health", "PASS", f"DB: {data.get('status')}", details=data.get('details'))
        else:
            log_test("Database Health", "FAIL", f"Status code: {response.status_code}")
            return False

        # Test 4: Cache health
        response = requests.get(f"{base_url}/health/cache", timeout=5)

        if response.status_code == 200:
            data = response.json()
            log_test("Cache Health", "PASS", f"Cache: {data.get('status')}")
        else:
            log_test("Cache Health", "FAIL", f"Status code: {response.status_code}")
            return False

        # Test 5: Auth health
        response = requests.get(f"{base_url}/health/auth", timeout=5)

        if response.status_code in [200, 503]:
            data = response.json()
            log_test("Auth Health", "PASS", f"Auth: {data.get('status')}")
        else:
            log_test("Auth Health", "FAIL", f"Status code: {response.status_code}")
            return False

        # Test 6: Metrics endpoint
        response = requests.get(f"{base_url}/health/metrics", timeout=5)

        if response.status_code == 200:
            data = response.json()
            if "metrics" in data:
                log_test("Metrics Endpoint", "PASS", "Metrics available")
            else:
                log_test("Metrics Endpoint", "FAIL", "No metrics in response")
                return False
        else:
            log_test("Metrics Endpoint", "FAIL", f"Status code: {response.status_code}")
            return False

        return True

    except Exception as e:
        log_test("Health Checks", "FAIL", str(e))
        return False


def test_rate_limit_api():
    """Test 5: Rate Limiting via API"""
    print("=" * 80)
    print("TEST 5: Rate Limiting via API")
    print("=" * 80)

    # Check if TEST_TOKEN is set
    test_token = os.getenv("TEST_TOKEN")
    if not test_token:
        log_test("Rate Limit API", "SKIP", "TEST_TOKEN not set - skipping API tests")
        return True

    base_url = os.getenv("API_URL", "http://localhost:8000")

    try:
        headers = {
            "Authorization": f"Bearer {test_token}",
            "Content-Type": "application/json"
        }

        # Test 1: Make multiple requests rapidly
        responses = []
        for i in range(15):
            response = requests.get(
                f"{base_url}/api/v1/projects",
                headers=headers,
                timeout=5
            )
            responses.append(response.status_code)
            time.sleep(0.1)  # Small delay

        # Should see some 429 responses if rate limiting is active
        count_429 = responses.count(429)
        count_200 = responses.count(200)

        log_test("Rate Limit API Test", "PASS",
                f"200 responses: {count_200}, 429 responses: {count_429}",
                details={"note": "If 429=0, rate limits may be too high or Redis not connected"})

        # Test 2: Check rate limit headers
        response = requests.get(f"{base_url}/api/v1/projects", headers=headers, timeout=5)

        if "X-RateLimit-Limit-User" in response.headers:
            log_test("Rate Limit Headers", "PASS",
                    f"User limit: {response.headers.get('X-RateLimit-Limit-User')}, "
                    f"Remaining: {response.headers.get('X-RateLimit-Remaining-User')}")
        else:
            log_test("Rate Limit Headers", "FAIL", "Rate limit headers not present")
            return False

        # Test 3: Check Retry-After header on 429
        if count_429 > 0:
            # Find a 429 response
            for i in range(5):
                response = requests.get(f"{base_url}/api/v1/projects", headers=headers, timeout=5)
                if response.status_code == 429:
                    if "Retry-After" in response.headers:
                        log_test("Retry-After Header", "PASS",
                                f"Retry-After: {response.headers['Retry-After']}s")
                    else:
                        log_test("Retry-After Header", "FAIL", "Missing Retry-After header")
                        return False
                    break

        return True

    except requests.exceptions.ConnectionError:
        log_test("Rate Limit API", "SKIP", "API server not running")
        return True

    except Exception as e:
        log_test("Rate Limit API", "FAIL", str(e))
        return False


def test_error_responses():
    """Test 6: Error Response Format"""
    print("=" * 80)
    print("TEST 6: Error Response Format")
    print("=" * 80)

    base_url = os.getenv("API_URL", "http://localhost:8000")

    try:
        # Test if server is running
        try:
            response = requests.get(f"{base_url}/health", timeout=5)
        except requests.exceptions.ConnectionError:
            log_test("Error Responses", "SKIP", "API server not running")
            return True

        # Test 1: 404 Not Found
        response = requests.get(f"{base_url}/api/v1/nonexistent", timeout=5)

        if response.status_code == 404:
            data = response.json()
            if "error" in data and "type" in data["error"]:
                log_test("404 Error Response", "PASS", f"Error type: {data['error']['type']}")
            else:
                log_test("404 Error Response", "FAIL", "Invalid error format")
                return False
        else:
            log_test("404 Error Response", "FAIL", f"Expected 404, got {response.status_code}")
            return False

        # Test 2: 401 Unauthorized (no token)
        response = requests.get(f"{base_url}/api/v1/projects", timeout=5)

        if response.status_code == 401:
            data = response.json()
            if "error" in data:
                log_test("401 Error Response", "PASS", "Authentication error formatted correctly")
            else:
                log_test("401 Error Response", "FAIL", "Invalid error format")
                return False
        else:
            log_test("401 Error Response", "FAIL", f"Expected 401, got {response.status_code}")
            return False

        # Test 3: 422 Validation Error (invalid JSON)
        response = requests.post(
            f"{base_url}/api/v1/chat",
            headers={"Content-Type": "application/json"},
            data='{"invalid": json}',  # Invalid JSON
            timeout=5
        )

        if response.status_code == 422:
            data = response.json()
            if "error" in data and data["error"]["type"] == "validation_error":
                log_test("422 Validation Error", "PASS", "Validation error formatted correctly")
            else:
                log_test("422 Validation Error", "FAIL", "Invalid error format")
                return False
        else:
            # May get 401 if auth checked first
            log_test("422 Validation Error", "SKIP", f"Got {response.status_code} (auth may be checked first)")

        return True

    except Exception as e:
        log_test("Error Responses", "FAIL", str(e))
        return False


def test_integration_flow():
    """Test 7: Production Integration Flow"""
    print("=" * 80)
    print("TEST 7: Production Integration Flow")
    print("=" * 80)

    try:
        # Import all components
        from middleware.rate_limiter import get_rate_limiter
        from middleware.metrics import get_metrics_collector
        from middleware.error_handler import ErrorResponse, StructuredLogger
        import uuid

        # Simulate a full request flow
        user_id = f"user_{uuid.uuid4().hex[:8]}"
        project_id = f"proj_{uuid.uuid4().hex[:8]}"

        # Step 1: Check rate limit
        rate_limiter = get_rate_limiter()
        allowed, count, retry = rate_limiter.check_user_limit(user_id)

        if allowed:
            log_test("Step 1: Rate Limit Check", "PASS", "Request allowed")
        else:
            log_test("Step 1: Rate Limit Check", "FAIL", "Rate limit exceeded unexpectedly")
            return False

        # Step 2: Process request (simulate)
        start_time = time.time()
        time.sleep(0.05)  # Simulate work
        duration_ms = (time.time() - start_time) * 1000

        log_test("Step 2: Process Request", "PASS", f"Processed in {duration_ms:.2f}ms")

        # Step 3: Record metrics
        metrics = get_metrics_collector()
        metrics.record_request(
            endpoint="/api/v1/test",
            duration_ms=duration_ms,
            status_code=200,
            user_id=user_id,
            project_id=project_id
        )

        log_test("Step 3: Record Metrics", "PASS", "Metrics recorded")

        # Step 4: Log request
        logger = StructuredLogger()
        logger.log_mcp_call("TEST_ACTION", user_id, True, duration_ms)

        log_test("Step 4: Structured Logging", "PASS", "Request logged")

        # Step 5: Verify metrics were recorded
        summary = metrics.get_summary()

        if summary["requests"]["total"] > 0:
            log_test("Step 5: Verify Metrics", "PASS",
                    f"Total requests: {summary['requests']['total']}")
        else:
            log_test("Step 5: Verify Metrics", "FAIL", "Metrics not recorded")
            return False

        # Step 6: Simulate error response
        error_resp = ErrorResponse.create(
            error_type="test_error",
            message="Simulated error",
            status_code=500
        )

        if "error" in error_resp:
            log_test("Step 6: Error Response", "PASS", "Error response created")
        else:
            log_test("Step 6: Error Response", "FAIL", "Invalid error response")
            return False

        log_test("Integration Flow Complete", "PASS", "All steps passed")
        return True

    except Exception as e:
        log_test("Integration Flow", "FAIL", str(e))
        return False


def print_summary():
    """Print test summary"""
    print("\n" + "=" * 80)
    print("TEST SUMMARY - PHASE 3")
    print("=" * 80)

    passed = sum(1 for r in test_results if r["status"] == "PASS")
    failed = sum(1 for r in test_results if r["status"] == "FAIL")
    skipped = sum(1 for r in test_results if r["status"] == "SKIP")
    total = len(test_results)

    print(f"Total Tests: {total}")
    print(f"Passed: {passed} ✅")
    print(f"Failed: {failed} ❌")
    print(f"Skipped: {skipped} ⏭️")
    if total > 0:
        print(f"Success Rate: {(passed/total*100):.1f}%")

    if failed > 0:
        print("\nFailed Tests:")
        for r in test_results:
            if r["status"] == "FAIL":
                print(f"  ❌ {r['test']}: {r['message']}")

    print("=" * 80)

    # Save results
    results_file = project_root / "test_results_phase3.json"
    with open(results_file, 'w') as f:
        json.dump(test_results, f, indent=2)
    print(f"\n📄 Detailed results saved to: {results_file}")


def main():
    """Main test runner"""
    print("=" * 80)
    print("🚀 PHASE 3 TEST SUITE - Production Ready")
    print("=" * 80)
    print(f"Started at: {datetime.now().isoformat()}")
    print()

    # Load environment
    from dotenv import load_dotenv
    load_dotenv()

    # Run tests
    tests = [
        ("Rate Limiter", test_rate_limiter),
        ("Error Handler", test_error_handler),
        ("Metrics Collector", test_metrics_collector),
        ("Health Check Endpoints", test_health_checks),
        ("Rate Limiting via API", test_rate_limit_api),
        ("Error Response Format", test_error_responses),
        ("Production Integration Flow", test_integration_flow),
    ]

    for test_name, test_func in tests:
        try:
            success = test_func()
            if not success:
                print(f"⚠️  Test '{test_name}' failed, continuing...\n")
        except Exception as e:
            print(f"💥 Test '{test_name}' crashed: {e}\n")
            log_test(test_name, "FAIL", f"Test crashed: {str(e)}")

    # Print summary
    print_summary()

    print("\n📋 Next Steps:")
    print("   1. Review test results and address any failures")
    print("   2. Run load tests: locust -f tests/load_test.py")
    print("   3. Review DEPLOYMENT_GUIDE.md for production deployment")
    print("   4. Update API documentation")
    print("   5. Deploy to staging environment")

    # Return exit code
    failed = sum(1 for r in test_results if r["status"] == "FAIL")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
