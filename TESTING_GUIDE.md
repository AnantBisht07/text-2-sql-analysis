# Testing Guide for Phase 3

## Quick Verification Checklist

Use this guide to verify all Phase 3 components are working correctly.

---

## Prerequisites Check

### 1. Verify Environment Variables

```bash
# Check if required variables are set
echo "DATABASE_URL: ${DATABASE_URL:0:20}..."
echo "REDIS_URL: $REDIS_URL"
echo "OA_WEB_URL: $OA_WEB_URL"

# Check optional variables
echo "RATE_LIMIT_USER: ${RATE_LIMIT_USER:-100 (default)}"
echo "RATE_LIMIT_PROJECT: ${RATE_LIMIT_PROJECT:-50 (default)}"
echo "AGNO_ENV: ${AGNO_ENV:-development (default)}"
```

### 2. Verify Dependencies

```bash
# Install dependencies if not already installed
pip install -r requirements.txt

# Check key packages
python -c "import redis; print('Redis client:', redis.__version__)"
python -c "import fastapi; print('FastAPI:', fastapi.__version__)"
python -c "import sqlalchemy; print('SQLAlchemy:', sqlalchemy.__version__)"
```

### 3. Check Redis Connectivity

```bash
# Test Redis connection
redis-cli -u $REDIS_URL ping
# Expected output: PONG

# Or use Python
python -c "
import redis
import os
r = redis.from_url(os.getenv('REDIS_URL', 'redis://localhost:6379/0'))
print('Redis ping:', r.ping())
"
```

### 4. Check Database Connectivity

```bash
# Test database connection
psql "$DATABASE_URL" -c "SELECT 1 as test;"
# Expected output:
#  test
# ------
#     1

# Or use Python
python -c "
from database.connection import get_db_session
with get_db_session() as session:
    result = session.execute('SELECT 1 as test')
    print('Database test:', result.fetchone()[0])
"
```

---

## Component Testing

### Test 1: Rate Limiter (Unit Tests)

Test the rate limiter in isolation:

```bash
# Run rate limiter tests
python -c "
import sys
sys.path.insert(0, '.')

from middleware.rate_limiter import RateLimiter
import uuid

# Create rate limiter with low limits for testing
limiter = RateLimiter(
    redis_url='redis://localhost:6379/0',
    user_limit=5,
    user_window=10
)

test_user = f'test_{uuid.uuid4().hex[:8]}'

# Test: Allow first 5 requests
print('Testing rate limiter...')
for i in range(5):
    allowed, count, retry = limiter.check_user_limit(test_user)
    print(f'  Request {i+1}: allowed={allowed}, count={count}')

# Test: Block 6th request
allowed, count, retry = limiter.check_user_limit(test_user)
print(f'  Request 6: allowed={allowed}, retry_after={retry}s')

if not allowed and retry > 0:
    print('✅ Rate limiter working correctly!')
else:
    print('❌ Rate limiter not working')

# Clean up
limiter.reset_limits(test_user)
"
```

Expected output:
```
Testing rate limiter...
  Request 1: allowed=True, count=1
  Request 2: allowed=True, count=2
  Request 3: allowed=True, count=3
  Request 4: allowed=True, count=4
  Request 5: allowed=True, count=5
  Request 6: allowed=False, retry_after=10s
✅ Rate limiter working correctly!
```

### Test 2: Metrics Collector (Unit Tests)

Test metrics collection:

```bash
python -c "
import sys
sys.path.insert(0, '.')

from middleware.metrics import MetricsCollector

print('Testing metrics collector...')
collector = MetricsCollector()

# Record some requests
for i in range(10):
    collector.record_request(
        endpoint='/api/v1/test',
        duration_ms=100 + (i * 10),
        status_code=200,
        user_id='user123',
        project_id='proj456'
    )

# Record cache operations
collector.record_cache_hit(True)
collector.record_cache_hit(True)
collector.record_cache_hit(False)

# Get metrics
print(f'  Total requests: {len(collector.request_durations)}')
print(f'  Avg duration: {collector.get_average_duration()}ms')
print(f'  p95 duration: {collector.get_percentile_duration(95)}ms')
print(f'  Cache hit rate: {collector.get_cache_hit_rate()}%')
print(f'  Error rate: {collector.get_error_rate()}%')

print('✅ Metrics collector working!')
"
```

### Test 3: Error Handler (Unit Tests)

Test error response creation:

```bash
python -c "
import sys
sys.path.insert(0, '.')

from middleware.error_handler import ErrorResponse, StructuredLogger

print('Testing error handler...')

# Test error response
error = ErrorResponse.create(
    error_type='test_error',
    message='Test message',
    status_code=400,
    request_id='test123'
)

print(f'  Error type: {error[\"error\"][\"type\"]}')
print(f'  Status code: {error[\"error\"][\"status_code\"]}')
print(f'  Has timestamp: {\"timestamp\" in error[\"error\"]}')

# Test structured logger (should not raise exceptions)
logger = StructuredLogger()
logger.log_authentication('user123', 'test@example.com', True)
logger.log_mcp_call('TEST', 'user123', True, 150.5)

print('✅ Error handler working!')
"
```

### Test 4: Health Checks (Component Tests)

Test individual health check functions:

```bash
python -c "
import sys
sys.path.insert(0, '.')

from api.v1.health import (
    check_service_health,
    check_database_health,
    check_cache_health,
    check_metrics_health
)

print('Testing health checks...')

# Test service health
service = check_service_health()
print(f'  Service: {service.status}')

# Test database health
db = check_database_health()
print(f'  Database: {db.status} (latency: {db.latency_ms}ms)')

# Test cache health
cache = check_cache_health()
print(f'  Cache: {cache.status}')

# Test metrics health
metrics = check_metrics_health()
print(f'  Metrics: {metrics.status}')

print('✅ Health checks working!')
"
```

---

## API Testing (With Running Server)

### Step 1: Start the Application

First, you need to start the application server:

```bash
# Option 1: Development mode with auto-reload
uvicorn main:app --reload --port 8000

# Option 2: Production mode with workers
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4

# Wait for server to start, you should see:
# INFO:     Uvicorn running on http://127.0.0.1:8000
```

### Step 2: Test Health Endpoints

Open a new terminal and test the health endpoints:

```bash
# Test overall health
curl http://localhost:8000/health | jq
# Expected: {"status": "healthy", "timestamp": "...", "checks": {...}}

# Test service health
curl http://localhost:8000/health/service | jq

# Test database health
curl http://localhost:8000/health/db | jq

# Test cache health
curl http://localhost:8000/health/cache | jq

# Test metrics
curl http://localhost:8000/health/metrics | jq
```

If you don't have `jq` installed:
```bash
# Windows (without jq)
curl http://localhost:8000/health

# Or use Python
python -c "
import requests
import json

response = requests.get('http://localhost:8000/health')
print(json.dumps(response.json(), indent=2))
"
```

### Step 3: Test Rate Limiting

Test rate limiting with rapid requests:

```bash
# Make 20 rapid requests to trigger rate limiting
for i in {1..20}; do
  echo "Request $i:"
  curl -i http://localhost:8000/health/service 2>/dev/null | head -1
  sleep 0.1
done

# You should see some "HTTP/1.1 429 Too Many Requests" responses
# with "Retry-After" headers
```

Or use Python:

```bash
python -c "
import requests
import time

print('Testing rate limiting...')
responses = []

for i in range(20):
    response = requests.get('http://localhost:8000/health/service')
    responses.append(response.status_code)
    print(f'Request {i+1}: {response.status_code}', end='')

    if response.status_code == 429:
        print(f' - Rate limited! Retry-After: {response.headers.get(\"Retry-After\")}s')
    else:
        print()

    time.sleep(0.1)

print(f'\n200 responses: {responses.count(200)}')
print(f'429 responses: {responses.count(429)}')
"
```

### Step 4: Test Error Responses

Test standardized error format:

```bash
# Test 404 Not Found
curl http://localhost:8000/api/v1/nonexistent | jq

# Expected:
# {
#   "error": {
#     "type": "not_found",
#     "message": "Not Found",
#     "status_code": 404,
#     "timestamp": "..."
#   }
# }

# Test 401 Unauthorized (no token)
curl http://localhost:8000/api/v1/projects | jq

# Expected:
# {
#   "error": {
#     "type": "authentication_error",
#     "message": "Missing or invalid authentication token",
#     "status_code": 401,
#     "timestamp": "..."
#   }
# }
```

### Step 5: Test Authenticated Endpoints (If you have a token)

If you have a test token:

```bash
# Set your test token
export TEST_TOKEN="your_test_token_here"

# Test authenticated request with rate limit headers
curl -i http://localhost:8000/api/v1/projects \
  -H "Authorization: Bearer $TEST_TOKEN" | grep -E "(HTTP|X-RateLimit)"

# Expected headers:
# HTTP/1.1 200 OK
# X-RateLimit-Limit-User: 100
# X-RateLimit-Remaining-User: 99
# X-Response-Time: 45.23ms
```

---

## Automated Test Suite

### Run Complete Phase 3 Test Suite

The most comprehensive way to test everything:

```bash
# Run Phase 3 test suite
python scripts/test_phase3_production.py

# Expected output:
# ================================================================================
# 🚀 PHASE 3 TEST SUITE - Production Ready
# ================================================================================
#
# ================================================================================
# TEST 1: Rate Limiter
# ================================================================================
# ✅ Initialize Rate Limiter: PASS
# ✅ User Limit - Allow Requests: PASS
# ✅ User Limit - Block After Limit: PASS
# ...
#
# ================================================================================
# TEST SUMMARY - PHASE 3
# ================================================================================
# Total Tests: 30
# Passed: 30 ✅
# Failed: 0 ❌
# Skipped: 0 ⏭️
# Success Rate: 100.0%
```

### Run Individual Test Categories

You can also run specific test functions:

```bash
# Test only rate limiter
python -c "
import sys
sys.path.insert(0, '.')
from scripts.test_phase3_production import test_rate_limiter
test_rate_limiter()
"

# Test only metrics
python -c "
import sys
sys.path.insert(0, '.')
from scripts.test_phase3_production import test_metrics_collector
test_metrics_collector()
"

# Test only health checks
python -c "
import sys
sys.path.insert(0, '.')
from scripts.test_phase3_production import test_health_checks
test_health_checks()
"
```

---

## Integration Testing

### Test Full Request Flow

Test a complete request flow with all middleware:

```bash
python -c "
import sys
sys.path.insert(0, '.')
from scripts.test_phase3_production import test_integration_flow

# This tests:
# 1. Rate limit check
# 2. Request processing
# 3. Metrics recording
# 4. Structured logging
# 5. Error response creation

test_integration_flow()
"
```

---

## Monitoring in Real-Time

### Watch Metrics in Real-Time

While the server is running, monitor metrics:

```bash
# Watch metrics every 5 seconds
watch -n 5 'curl -s http://localhost:8000/health/metrics | jq ".metrics"'

# Or use Python for formatted output
python -c "
import requests
import json
import time

while True:
    response = requests.get('http://localhost:8000/health/metrics')
    data = response.json()

    if 'metrics' in data:
        metrics = data['metrics']
        print('\n' + '='*60)
        print('METRICS SNAPSHOT')
        print('='*60)
        print(f'Uptime: {metrics[\"uptime\"][\"seconds\"]}s')
        print(f'Total Requests: {metrics[\"requests\"][\"total\"]}')
        print(f'Avg Duration: {metrics[\"requests\"][\"avg_duration_ms\"]}ms')
        print(f'p95 Duration: {metrics[\"requests\"][\"p95_duration_ms\"]}ms')
        print(f'Cache Hit Rate: {metrics[\"cache\"][\"hit_rate\"]}%')
        print(f'Error Rate: {metrics[\"errors\"][\"rate\"]}%')

    time.sleep(5)
"
```

### Check Redis Keys

Monitor rate limiting and caching in Redis:

```bash
# View all rate limit keys
redis-cli -u $REDIS_URL KEYS "rate_limit:*"

# View all token cache keys
redis-cli -u $REDIS_URL KEYS "token_cache:*"

# View all metrics keys
redis-cli -u $REDIS_URL KEYS "metrics:*"

# Get specific user's rate limit count
redis-cli -u $REDIS_URL ZCARD "rate_limit:user:USER_ID"
```

---

## Load Testing (Optional)

### Simple Load Test

Test how the system handles load:

```bash
# Create a simple load test script
cat > load_test.sh << 'EOF'
#!/bin/bash

echo "Starting load test..."
echo "Making 100 concurrent requests..."

for i in {1..100}; do
  curl -s http://localhost:8000/health/service > /dev/null &
done

wait

echo "Load test complete!"
echo "Check metrics:"
curl -s http://localhost:8000/health/metrics | jq ".metrics.requests"
EOF

chmod +x load_test.sh
./load_test.sh
```

### Using Apache Bench (if installed)

```bash
# Install Apache Bench
# Ubuntu: sudo apt-get install apache2-utils
# Mac: brew install httpie

# Run load test
ab -n 1000 -c 10 http://localhost:8000/health/service

# -n 1000: Total requests
# -c 10: Concurrent requests
```

---

## Troubleshooting Tests

### Common Issues

#### 1. Redis Connection Failed

**Error:** `Redis connection failed` or `Cache unavailable`

**Fix:**
```bash
# Check Redis is running
redis-cli ping

# Start Redis if not running
# Ubuntu: sudo systemctl start redis
# Mac: brew services start redis

# Check REDIS_URL
echo $REDIS_URL

# Test connection
redis-cli -u $REDIS_URL ping
```

#### 2. Database Connection Failed

**Error:** `Database connection failed` or `Database unavailable`

**Fix:**
```bash
# Check DATABASE_URL
echo $DATABASE_URL

# Test connection
psql "$DATABASE_URL" -c "SELECT 1;"

# Check PostgreSQL is running
# Ubuntu: sudo systemctl status postgresql
```

#### 3. Import Errors

**Error:** `ModuleNotFoundError: No module named 'X'`

**Fix:**
```bash
# Reinstall dependencies
pip install -r requirements.txt

# Or install specific package
pip install redis fastapi sqlalchemy
```

#### 4. Server Not Starting

**Error:** `Address already in use` or port conflicts

**Fix:**
```bash
# Check what's using port 8000
# Windows:
netstat -ano | findstr :8000

# Linux/Mac:
lsof -i :8000

# Kill the process or use different port
uvicorn main:app --port 8001
```

---

## Verification Checklist

Use this checklist to ensure everything is working:

### Unit Tests
- [ ] Rate limiter allows requests within limit
- [ ] Rate limiter blocks requests over limit
- [ ] Rate limiter calculates retry_after correctly
- [ ] Metrics collector records requests
- [ ] Metrics collector calculates averages
- [ ] Metrics collector calculates percentiles
- [ ] Error handler creates standardized responses
- [ ] Structured logger doesn't crash

### Component Tests
- [ ] Database health check succeeds
- [ ] Cache health check succeeds
- [ ] Service health check succeeds
- [ ] Metrics health check succeeds

### API Tests (with server running)
- [ ] `/health` returns 200 with all checks
- [ ] `/health/db` shows database healthy
- [ ] `/health/cache` shows cache status
- [ ] `/health/metrics` returns metrics summary
- [ ] Rate limiting returns 429 after limit
- [ ] Error responses follow standard format
- [ ] Response includes `X-Response-Time` header
- [ ] Rate limit responses include `X-RateLimit-*` headers

### Integration Tests
- [ ] Full request flow works end-to-end
- [ ] Metrics are recorded correctly
- [ ] Logs are structured properly
- [ ] Rate limits persist across requests

---

## Next Steps After Testing

Once all tests pass:

1. **Review Test Results**
   - Check `test_results_phase3.json` for details
   - Address any failures or warnings

2. **Configure for Production**
   - Set production environment variables
   - Adjust rate limits for your use case
   - Configure monitoring alerts

3. **Deploy to Staging**
   - Follow [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)
   - Run tests in staging environment
   - Monitor for 24-48 hours

4. **Production Deployment**
   - Follow production deployment checklist
   - Enable monitoring and alerts
   - Set up backup procedures

---

## Getting Help

If tests fail or you encounter issues:

1. Check the error message carefully
2. Review the troubleshooting section above
3. Check application logs for details
4. Verify environment variables are set correctly
5. Ensure Redis and PostgreSQL are running
6. Consult [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for detailed troubleshooting

---

**Last Updated:** 2026-01-27
**Version:** 3.0.0
