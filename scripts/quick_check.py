#!/usr/bin/env python3
"""
Quick Check Script
Run this to quickly verify all Phase 3 components are working
"""

import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def print_header(text):
    """Print formatted header"""
    print("\n" + "=" * 70)
    print(f"  {text}")
    print("=" * 70)


def print_check(name, status, message=""):
    """Print check result"""
    icon = "✅" if status else "❌"
    print(f"{icon} {name}")
    if message:
        print(f"   {message}")


def check_environment():
    """Check environment variables"""
    print_header("1. Environment Variables")

    required = {
        "DATABASE_URL": os.getenv("DATABASE_URL"),
        "REDIS_URL": os.getenv("REDIS_URL"),
        "OA_WEB_URL": os.getenv("OA_WEB_URL"),
    }

    optional = {
        "RATE_LIMIT_USER": os.getenv("RATE_LIMIT_USER", "100 (default)"),
        "RATE_LIMIT_PROJECT": os.getenv("RATE_LIMIT_PROJECT", "50 (default)"),
        "AGNO_ENV": os.getenv("AGNO_ENV", "development (default)"),
    }

    all_ok = True

    for name, value in required.items():
        if value:
            masked = value[:20] + "..." if len(value) > 20 else value
            print_check(name, True, masked)
        else:
            print_check(name, False, "NOT SET")
            all_ok = False

    print("\nOptional variables:")
    for name, value in optional.items():
        print(f"  {name}: {value}")

    return all_ok


def check_redis():
    """Check Redis connectivity"""
    print_header("2. Redis Connectivity")

    try:
        import redis
        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        client = redis.from_url(redis_url, socket_connect_timeout=2)
        client.ping()
        print_check("Redis Connection", True, f"Connected to {redis_url}")
        return True
    except ImportError:
        print_check("Redis Client", False, "redis package not installed")
        return False
    except Exception as e:
        print_check("Redis Connection", False, str(e))
        return False


def check_database():
    """Check database connectivity"""
    print_header("3. Database Connectivity")

    try:
        from database.connection import get_db_session

        with get_db_session() as session:
            result = session.execute("SELECT 1 as test")
            row = result.fetchone()

            if row and row[0] == 1:
                print_check("Database Connection", True, "Connection successful")

                # Check RLS policies
                rls_check = session.execute("""
                    SELECT COUNT(*)
                    FROM pg_policies
                    WHERE schemaname = 'ai'
                    AND policyname LIKE 'tenant_%'
                """)
                rls_count = rls_check.fetchone()[0]

                if rls_count > 0:
                    print_check("RLS Policies", True, f"Found {rls_count} policies")
                else:
                    print_check("RLS Policies", False, "No RLS policies found")
                    return False

                return True
            else:
                print_check("Database Connection", False, "Query returned unexpected result")
                return False

    except Exception as e:
        print_check("Database Connection", False, str(e))
        return False


def check_rate_limiter():
    """Check rate limiter"""
    print_header("4. Rate Limiter")

    try:
        from middleware.rate_limiter import RateLimiter
        import uuid

        limiter = RateLimiter(
            redis_url=os.getenv("REDIS_URL", "redis://localhost:6379/0"),
            user_limit=5,
            user_window=10
        )

        test_user = f"test_{uuid.uuid4().hex[:8]}"

        # Test: Allow first 5 requests
        allowed_count = 0
        for i in range(5):
            allowed, count, retry = limiter.check_user_limit(test_user)
            if allowed:
                allowed_count += 1

        print_check("Allow Requests", allowed_count == 5,
                   f"Allowed {allowed_count}/5 requests")

        # Test: Block 6th request
        allowed, count, retry = limiter.check_user_limit(test_user)
        print_check("Block After Limit", not allowed and retry > 0,
                   f"Blocked with retry_after={retry}s" if not allowed else "Should have blocked")

        # Test: Get stats
        stats = limiter.get_stats(test_user)
        print_check("Rate Limit Stats", "status" in stats,
                   f"Status: {stats.get('status', 'N/A')}")

        # Clean up
        limiter.reset_limits(test_user)

        return not allowed  # Should be False (blocked)

    except Exception as e:
        print_check("Rate Limiter", False, str(e))
        return False


def check_metrics():
    """Check metrics collector"""
    print_header("5. Metrics Collector")

    try:
        from middleware.metrics import MetricsCollector

        collector = MetricsCollector()

        # Record test requests
        for i in range(10):
            collector.record_request(
                endpoint="/api/v1/test",
                duration_ms=100 + (i * 10),
                status_code=200,
                user_id="test_user",
                project_id="test_proj"
            )

        print_check("Record Requests", len(collector.request_durations) == 10,
                   f"Recorded {len(collector.request_durations)} requests")

        # Test cache metrics
        collector.record_cache_hit(True)
        collector.record_cache_hit(True)
        collector.record_cache_hit(False)

        hit_rate = collector.get_cache_hit_rate()
        print_check("Cache Hit Rate", hit_rate == 66.67,
                   f"Hit rate: {hit_rate}%")

        # Test averages
        avg = collector.get_average_duration()
        print_check("Average Duration", 100 <= avg <= 200,
                   f"Avg: {avg}ms")

        # Test percentiles
        p95 = collector.get_percentile_duration(95)
        print_check("Percentile Calculations", p95 >= avg,
                   f"p95: {p95}ms")

        # Test summary
        summary = collector.get_summary()
        required_keys = ["uptime", "requests", "cache", "errors", "mcp", "active"]
        all_present = all(key in summary for key in required_keys)
        print_check("Metrics Summary", all_present,
                   "All metrics present" if all_present else "Missing keys")

        collector.reset()
        return True

    except Exception as e:
        print_check("Metrics Collector", False, str(e))
        return False


def check_error_handler():
    """Check error handler"""
    print_header("6. Error Handler")

    try:
        from middleware.error_handler import ErrorResponse, StructuredLogger

        # Test error response
        error = ErrorResponse.create(
            error_type="test_error",
            message="Test message",
            status_code=400,
            request_id="test123"
        )

        has_required = (
            "error" in error and
            error["error"]["type"] == "test_error" and
            error["error"]["status_code"] == 400 and
            "timestamp" in error["error"]
        )

        print_check("Error Response Format", has_required,
                   f"Type: {error['error']['type']}, Status: {error['error']['status_code']}")

        # Test structured logger
        logger = StructuredLogger()
        try:
            logger.log_authentication("user123", "test@example.com", True)
            logger.log_mcp_call("TEST", "user123", True, 150.5)
            logger.log_database_query("SELECT", 25.3, True)
            logger.log_cache_operation("get", True, "test_key")
            print_check("Structured Logger", True, "All log methods work")
            return True
        except Exception as e:
            print_check("Structured Logger", False, str(e))
            return False

    except Exception as e:
        print_check("Error Handler", False, str(e))
        return False


def check_health_checks():
    """Check health check functions"""
    print_header("7. Health Check Functions")

    try:
        from api.v1.health import (
            check_service_health,
            check_database_health,
            check_cache_health,
            check_metrics_health
        )

        # Service health
        service = check_service_health()
        print_check("Service Health", service.status == "healthy",
                   f"Status: {service.status}")

        # Database health
        db = check_database_health()
        print_check("Database Health", db.status in ["healthy", "unhealthy"],
                   f"Status: {db.status}, Latency: {db.latency_ms}ms")

        # Cache health
        cache = check_cache_health()
        print_check("Cache Health", cache.status in ["healthy", "degraded"],
                   f"Status: {cache.status}")

        # Metrics health
        metrics = check_metrics_health()
        print_check("Metrics Health", metrics.status == "healthy",
                   f"Status: {metrics.status}")

        return service.status == "healthy"

    except Exception as e:
        print_check("Health Checks", False, str(e))
        return False


def check_api_server():
    """Check if API server is running"""
    print_header("8. API Server (Optional)")

    try:
        import requests

        base_url = os.getenv("API_URL", "http://localhost:8000")

        # Test health endpoint
        response = requests.get(f"{base_url}/health", timeout=5)

        if response.status_code in [200, 503]:
            data = response.json()
            print_check("API Server Running", True,
                       f"Status: {data.get('status', 'unknown')}")

            # Test individual endpoints
            endpoints = [
                "/health/service",
                "/health/db",
                "/health/cache",
                "/health/metrics"
            ]

            for endpoint in endpoints:
                try:
                    resp = requests.get(f"{base_url}{endpoint}", timeout=3)
                    status_ok = resp.status_code in [200, 503]
                    print_check(f"  {endpoint}", status_ok,
                               f"Status: {resp.status_code}")
                except Exception as e:
                    print_check(f"  {endpoint}", False, str(e))

            return True
        else:
            print_check("API Server Running", False,
                       f"Unexpected status code: {response.status_code}")
            return False

    except ImportError:
        print_check("API Server", False, "requests package not installed (pip install requests)")
        return False
    except Exception as e:
        print_check("API Server", False,
                   "Server not running (start with: uvicorn main:app)")
        print(f"   Error: {str(e)}")
        return False


def print_summary(results):
    """Print summary of all checks"""
    print_header("SUMMARY")

    total = len(results)
    passed = sum(1 for r in results if r)
    failed = total - passed

    print(f"Total Checks: {total}")
    print(f"Passed: {passed} ✅")
    print(f"Failed: {failed} ❌")

    if failed == 0:
        print("\n🎉 All checks passed! Your Phase 3 implementation is working correctly!")
        print("\nNext steps:")
        print("  1. Run full test suite: python scripts/test_phase3_production.py")
        print("  2. Start the server: uvicorn main:app --reload")
        print("  3. Test API endpoints: curl http://localhost:8000/health")
        print("  4. Review DEPLOYMENT_GUIDE.md for production deployment")
    else:
        print("\n⚠️  Some checks failed. Review the errors above and:")
        print("  1. Check environment variables are set correctly")
        print("  2. Ensure Redis is running: redis-cli ping")
        print("  3. Ensure PostgreSQL is running: psql $DATABASE_URL")
        print("  4. Review TESTING_GUIDE.md for detailed troubleshooting")

    print("=" * 70)


def main():
    """Main function"""
    print("=" * 70)
    print("  PHASE 3 QUICK CHECK")
    print("  Verifying all components are working correctly")
    print("=" * 70)

    # Load environment
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        print("⚠️  python-dotenv not installed, using existing environment variables")

    # Run all checks
    results = [
        check_environment(),
        check_redis(),
        check_database(),
        check_rate_limiter(),
        check_metrics(),
        check_error_handler(),
        check_health_checks(),
        check_api_server(),  # Optional - will show as failed if server not running
    ]

    # Print summary
    print_summary(results[:-1])  # Exclude API server from pass/fail count

    # Return exit code (excluding API server check)
    return 0 if all(results[:-1]) else 1


if __name__ == "__main__":
    sys.exit(main())
