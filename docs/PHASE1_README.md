# Phase 1: Authentication & Project Isolation - Implementation Guide

**Status:** ✅ Implemented
**Date:** 2026-01-27
**Phase:** 1 of 3

---

## Overview

Phase 1 implements authentication and multi-tenant project isolation for the Text-to-SQL service, integrating with OpenAnalyst's authentication system.

### What's Implemented

1. **Database Schema** - Projects table with Row-Level Security (RLS)
2. **Redis Caching** - Token validation with sliding expiration (10 min TTL)
3. **Authentication Middleware** - Opaque token validation with OA Web
4. **ComposeIO Toolkit Updates** - Support for user access_token
5. **VirtualSQLTools Updates** - Pass access_token through to MCP
6. **Chat API Endpoint** - Authenticated endpoint with project isolation
7. **Agent Factory** - Per-request agent creation with access_token

---

## Architecture

```
┌─────────────────┐
│ OA Desktop      │
│ (User)          │
└────────┬────────┘
         │ Authorization: Bearer <access_token>
         │ X-Project-ID: proj_123
         ↓
┌─────────────────────────────────────────────────────────────┐
│ /api/v1/chat Endpoint                                        │
│ 1. Extract & validate token (with Redis cache)              │
│ 2. Verify project access                                    │
│ 3. Set RLS context (project_id, user_id)                    │
│ 4. Create SQL Agent with access_token                       │
│ 5. Execute query                                            │
└────────┬────────────────────────────────────────────────────┘
         │
         ├─► SQL Agent (per-request)
         │   └─► VirtualSQLTools (with access_token)
         │       ├─► Real DB (PostgreSQL with RLS)
         │       └─► ComposeIOToolkit (with access_token)
         │           └─► MCP Server (Gmail/Slack APIs)
         │
         └─► Response with results
```

---

## Prerequisites

### Environment Variables

Add to your `.env` file:

```bash
# Database
DB_URL=postgresql://ai:ai@localhost:5433/ai

# Redis Cache
REDIS_URL=redis://localhost:6379/0
TOKEN_CACHE_TTL=600  # 10 minutes

# Authentication
OA_WEB_URL=https://your-openanalyst-web-url.com

# MCP Integration
MCP_SERVER_URL=https://your-mcp-server-url.com

# Optional: Mock Mode for Testing
USE_MOCK_MCP=false
```

### Dependencies

Install required packages:

```bash
pip install redis==5.2.2
# All other dependencies already in requirements.txt
```

---

## Installation & Setup

### Step 1: Start Services

```bash
# Start PostgreSQL and Redis using Docker Compose
cd text-2-sql_openanalyst-main
docker-compose up -d pgvector redis
```

Verify services are running:

```bash
# Check PostgreSQL
docker-compose ps pgvector

# Check Redis
docker-compose ps redis
redis-cli ping  # Should return PONG
```

### Step 2: Run Database Migration

```bash
# Run migration script
python scripts/run_migration_001.py
```

Expected output:

```
🚀 MIGRATION RUNNER: 001_add_project_isolation.sql
📂 Reading migration file: migrations/001_add_project_isolation.sql
🔌 Connecting to database...
🚀 Running migration...
✅ Migration SQL executed successfully

📊 VALIDATION RESULTS:
✅ projects_table_exists: PASS
✅ agno_sessions_project_id_column: PASS
✅ agno_sessions_rls_enabled: PASS
✅ agno_sessions_rls_policy: PASS
✅ helper_functions_exist: PASS
✅ indexes_created: PASS

✅ ALL VALIDATION CHECKS PASSED
💾 Committing transaction...
✅ Migration committed successfully

🧪 TESTING BASIC OPERATIONS
1️⃣ Test: Create test project...
   ✅ Project created: test-project-migration-001
2️⃣ Test: Set tenant context...
   ✅ Tenant context set
3️⃣ Test: Verify tenant context...
   ✅ Current project: test-project-migration-001
4️⃣ Test: Verify project access...
   ✅ Has access: true
5️⃣ Test: Row-Level Security...
   ✅ RLS enabled on child tables

🎉 MIGRATION COMPLETED SUCCESSFULLY
```

### Step 3: Update Application Code

The chat endpoint is already created at `api/v1/chat.py`. You need to integrate it into your FastAPI application:

**In `app/main.py` (or your main FastAPI app file):**

```python
from fastapi import FastAPI
from api.v1.chat import router as chat_router

app = FastAPI()

# Include chat router
app.include_router(chat_router)

# Your other routes...
```

### Step 4: Run Tests

```bash
# Run Phase 1 test suite
python scripts/test_phase1_authentication.py
```

Expected output:

```
🚀 PHASE 1 TEST SUITE - Authentication & Project Isolation
============================================================

TEST 1: Environment Variables
✅ Env var: DB_URL: PASS
✅ Env var: REDIS_URL: PASS
✅ Env var: OA_WEB_URL: PASS
✅ Env var: MCP_SERVER_URL: PASS

TEST 2: Redis Connection
✅ Redis Connection: PASS
✅ Redis Info: PASS

TEST 3: Database Connection
✅ Database Connection: PASS
✅ Migration Applied: PASS

TEST 4: Authentication Middleware
✅ Cache Set: PASS
✅ Cache Get: PASS
✅ Cache Delete: PASS
✅ Cache Stats: PASS

TEST 5: Project Context Setup
✅ Create Project: PASS
✅ Set Tenant Context: PASS
✅ Verify Context: PASS
✅ Project Access: PASS

TEST 6: ComposeIO Toolkit
✅ ComposeIO Init: PASS
✅ Access Token in Headers: PASS
✅ Auth Source Header: PASS

TEST 7: Virtual SQL Tools
✅ VirtualSQLTools Init: PASS
✅ Access Token Passed: PASS

TEST 8: Agent Creation
✅ Agent Creation: PASS
✅ Agent Has Virtual Tools: PASS

============================================================
TEST SUMMARY
Total Tests: 23
Passed: 23 ✅
Failed: 0 ❌
Success Rate: 100.0%
============================================================
```

### Step 5: Start Application

```bash
# Start the application
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## API Usage

### Endpoint: `/api/v1/chat`

**Method:** POST

**Headers:**
```
Authorization: Bearer <access_token_from_openanalyst>
X-Project-ID: <project_id>  # Optional, can be in body
Content-Type: application/json
```

**Request Body:**
```json
{
  "message": "Show me my latest 5 emails from Bob",
  "project_id": "proj_abc123",  // Optional if in header
  "session_id": "sess_xyz789"   // Optional
}
```

**Response:**
```json
{
  "project_id": "proj_abc123",
  "user_id": "user_xyz",
  "message": "Show me my latest 5 emails from Bob",
  "response": "Here are your latest 5 emails from Bob:\n\n| Subject | From | Date |\n|---------|------|------|\n| Weekly Report | bob@company.com | 2026-01-27 |",
  "timestamp": "2026-01-27T10:30:00Z",
  "session_id": "sess_xyz789"
}
```

**Error Response (401 Unauthorized):**
```json
{
  "detail": "Invalid or expired token"
}
```

**Error Response (403 Forbidden):**
```json
{
  "detail": "Access denied to project proj_abc123"
}
```

### Health Check Endpoints

```bash
# Basic health check
GET /api/v1/health

# Authentication health check
GET /api/v1/health/auth
```

---

## Testing

### Manual Testing with cURL

```bash
# Set your access token (get from OpenAnalyst login)
export ACCESS_TOKEN="your_access_token_here"
export PROJECT_ID="your_project_id_here"

# Test basic query
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "X-Project-ID: $PROJECT_ID" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Show me my latest 5 emails"
  }'

# Test with project_id in body
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Show me customers with revenue > 1000",
    "project_id": "'"$PROJECT_ID"'"
  }'

# Health check
curl http://localhost:8000/api/v1/health

# Auth health check
curl http://localhost:8000/api/v1/health/auth
```

### Testing Token Caching

```bash
# First request (cache miss - calls OA Web)
time curl -X POST http://localhost:8000/api/v1/chat \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "X-Project-ID: $PROJECT_ID" \
  -H "Content-Type: application/json" \
  -d '{"message": "Show me orders"}'

# Second request (cache hit - fast)
time curl -X POST http://localhost:8000/api/v1/chat \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "X-Project-ID: $PROJECT_ID" \
  -H "Content-Type: application/json" \
  -d '{"message": "Show me products"}'

# Should be significantly faster on second request
```

### Testing Project Isolation

```bash
# User A creates data in their project
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Authorization: Bearer $USER_A_TOKEN" \
  -H "X-Project-ID: project_a" \
  -d '{"message": "Show me orders"}'

# User B should NOT see User A's data
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Authorization: Bearer $USER_B_TOKEN" \
  -H "X-Project-ID: project_b" \
  -d '{"message": "Show me orders"}'

# User B trying to access User A's project should be denied
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Authorization: Bearer $USER_B_TOKEN" \
  -H "X-Project-ID: project_a" \
  -d '{"message": "Show me orders"}'
# Expected: 403 Forbidden
```

---

## Monitoring & Debugging

### Check Redis Cache Stats

```python
from middleware.auth import get_cache_stats

stats = get_cache_stats()
print(f"Cache Status: {stats['status']}")
print(f"Total Keys: {stats['total_keys']}")
print(f"Hit Rate: {stats['hit_rate']}%")
```

### Check Project Data

```sql
-- List all projects
SELECT * FROM ai.projects ORDER BY created_at DESC;

-- Check project activity
SELECT
    project_id,
    owner_email,
    created_at,
    last_active_at,
    (NOW() - last_active_at) as inactive_duration
FROM ai.projects
ORDER BY last_active_at DESC;

-- Verify RLS is enabled
SELECT schemaname, tablename, rowsecurity
FROM pg_tables
WHERE schemaname = 'ai' AND rowsecurity = true;

-- List RLS policies
SELECT schemaname, tablename, policyname, cmd
FROM pg_policies
WHERE schemaname = 'ai';
```

### Debug Authentication Issues

```bash
# Check Redis connection
redis-cli ping

# Monitor Redis activity
redis-cli MONITOR

# Check cached tokens
redis-cli KEYS "auth:token:*"

# Get specific token details
redis-cli GET "auth:token:<token_hash>"

# Check TTL
redis-cli TTL "auth:token:<token_hash>"
```

### Check Application Logs

```bash
# Check for authentication errors
grep "❌ Authentication" logs/app.log

# Check for project access denials
grep "Access denied" logs/app.log

# Check for cache hits/misses
grep "Cache HIT\|Cache MISS" logs/app.log
```

---

## Troubleshooting

### Issue 1: "Redis connection failed"

**Solution:**
```bash
# Check if Redis is running
docker-compose ps redis

# Restart Redis
docker-compose restart redis

# Check Redis logs
docker-compose logs redis
```

### Issue 2: "Missing Authorization header"

**Solution:**
- Ensure you're sending `Authorization: Bearer <token>` header
- Check token is not empty or malformed

### Issue 3: "project_id is required"

**Solution:**
- Provide project_id either in `X-Project-ID` header OR request body
- Example: `-H "X-Project-ID: proj_123"`

### Issue 4: "Access denied to project"

**Solution:**
- User can only access projects they own
- Check `ai.projects` table to verify ownership
- Ensure correct user_id is authenticated

### Issue 5: "Token validation failed"

**Solution:**
- Check OA_WEB_URL is correct
- Verify token is valid (test with OA Web directly)
- Check network connectivity to OA Web

### Issue 6: "Migration validation failed"

**Solution:**
```bash
# Check what failed
psql $DB_URL -c "SELECT * FROM ai.validate_migration_001()"

# Rollback and retry
# See rollback section in migration file
```

---

## Performance Metrics

### Expected Performance

| Metric | Target | Notes |
|--------|--------|-------|
| Token validation (cache hit) | <10ms | Redis lookup |
| Token validation (cache miss) | <1s | OA Web API call |
| Cache hit rate | >95% | After warmup |
| Project context setup | <50ms | Database function call |
| Agent creation | <200ms | Per-request overhead |
| Total request overhead | <300ms | Excluding query execution |

### Monitoring Cache Performance

```python
# Add to your monitoring
from middleware.auth import get_cache_stats

def log_cache_metrics():
    stats = get_cache_stats()
    logger.info(f"Cache hit rate: {stats['hit_rate']}%")
    logger.info(f"Total cached tokens: {stats['total_keys']}")
```

---

## Security Considerations

### Token Security

- ✅ Tokens are hashed (SHA256) before using as cache keys
- ✅ Tokens are transmitted via HTTPS (production requirement)
- ✅ Tokens have sliding expiration (10 min TTL)
- ✅ Tokens are validated with OA Web on cache miss

### Project Isolation

- ✅ Row-Level Security (RLS) enabled on all data tables
- ✅ Tenant context set before every query
- ✅ Project ownership verified before access
- ✅ No cross-project data leakage

### Best Practices

1. **Always use HTTPS in production** - Never transmit tokens over HTTP
2. **Set TOKEN_CACHE_TTL appropriately** - Balance performance vs security
3. **Monitor failed authentication attempts** - Detect potential attacks
4. **Regularly audit project access** - Review ownership and permissions

---

## Next Steps

### Phase 2: Project Management & Isolation (Week 2)

- [ ] Project sharing (multiple users per project)
- [ ] Project management APIs (create, delete, transfer)
- [ ] Enhanced RLS testing
- [ ] Project metadata management

### Phase 3: Production Ready (Week 3)

- [ ] Rate limiting per project
- [ ] Advanced error handling
- [ ] Performance monitoring
- [ ] Comprehensive documentation

---

## Files Created/Modified

### Created Files

```
migrations/001_add_project_isolation.sql
scripts/run_migration_001.py
scripts/test_phase1_authentication.py
middleware/__init__.py
middleware/auth.py
api/__init__.py
api/v1/__init__.py
api/v1/chat.py
docs/PHASE1_README.md
```

### Modified Files

```
compose.yaml (added Redis service)
requirements.txt (added redis==5.2.2)
tools/compose_io_toolkit.py (added access_token parameter)
core/virtual_db/virtual_sql_tools.py (added access_token parameter)
agents/sql/sql_agent.py (added create_sql_agent_with_access_token)
```

---

## Support

For issues or questions:

1. Check troubleshooting section above
2. Review test script output: `test_results_phase1.json`
3. Check application logs
4. Refer to [IMPLEMENTATION_PLAN_AUTHENTICATION.md](../IMPLEMENTATION_PLAN_AUTHENTICATION.md)

---

**Phase 1 Status:** ✅ Complete
**Last Updated:** 2026-01-27
**Next Phase:** Project Management & Isolation
