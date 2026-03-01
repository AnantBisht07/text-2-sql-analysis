# Postman Testing Guide - End-to-End Chat Flow

Complete guide for testing the chat endpoint and all Phase 3 features using Postman.

---

## Prerequisites

1. **Start the Server:**
   ```bash
   uvicorn main:app --reload --port 8000
   ```

2. **Get Authentication Token:**
   - You need a valid OA Web token
   - Get it from your OA Web instance or use a test token

3. **Have Postman Installed:**
   - Download from https://www.postman.com/downloads/

---

## Setup Postman Environment

### Step 1: Create Environment Variables

1. Click **Environments** in Postman sidebar
2. Click **+ Create Environment**
3. Name it: `OpenAnalyst Local`
4. Add these variables:

| Variable | Initial Value | Current Value |
|----------|--------------|---------------|
| `base_url` | `http://localhost:8000` | `http://localhost:8000` |
| `auth_token` | `your_oa_web_token_here` | `your_oa_web_token_here` |
| `project_id` | `test_project_001` | `test_project_001` |
| `user_id` | `user_123` | `user_123` |

5. Click **Save**
6. Select this environment from the dropdown in top-right

---

## Test 1: Health Checks (Verify System is Working)

### 1.1 Overall Health Check

**Request:**
```
Method: GET
URL: {{base_url}}/health
Headers: (none required)
```

**Expected Response (200 OK):**
```json
{
  "status": "healthy",
  "timestamp": "2026-01-27T10:00:00Z",
  "checks": {
    "service": {
      "status": "healthy",
      "message": "Service is running"
    },
    "database": {
      "status": "healthy",
      "message": "Database connection successful",
      "latency_ms": 12.5,
      "details": {
        "rls_policies": 5,
        "rls_enabled": true
      }
    },
    "cache": {
      "status": "healthy",
      "message": "Cache is available",
      "latency_ms": 3.2
    },
    "rate_limiter": {
      "status": "healthy",
      "message": "Rate limiter is operational"
    },
    "auth": {
      "status": "healthy",
      "message": "Authentication system is operational"
    }
  }
}
```

**What to Check:**
- ✅ Status is `healthy` or `degraded` (not `unhealthy`)
- ✅ Database shows `rls_enabled: true`
- ✅ All components have status

### 1.2 Database Health

**Request:**
```
Method: GET
URL: {{base_url}}/health/db
```

**What to Check:**
- ✅ `status: "healthy"`
- ✅ `rls_policies` > 0
- ✅ `latency_ms` < 100ms

### 1.3 Metrics (Initial State)

**Request:**
```
Method: GET
URL: {{base_url}}/health/metrics
```

**Expected Response:**
```json
{
  "status": "healthy",
  "timestamp": "2026-01-27T10:00:00Z",
  "metrics": {
    "uptime": {
      "seconds": 120,
      "started_at": "2026-01-27T09:58:00Z"
    },
    "requests": {
      "total": 0,
      "avg_duration_ms": 0,
      "p95_duration_ms": 0,
      "p99_duration_ms": 0,
      "by_endpoint": {}
    },
    "cache": {
      "hits": 0,
      "misses": 0,
      "hit_rate": 0
    },
    "errors": {
      "total": 0,
      "rate": 0,
      "by_type": {}
    }
  }
}
```

**What to Check:**
- ✅ Response contains metrics
- ✅ Note initial values (you'll compare later)

---

## Test 2: Authentication Tests

### 2.1 Test Without Token (Should Fail)

**Request:**
```
Method: POST
URL: {{base_url}}/api/v1/chat
Headers:
  Content-Type: application/json
Body (raw JSON):
{
  "message": "Test message",
  "context": {}
}
```

**Expected Response (401 Unauthorized):**
```json
{
  "error": {
    "type": "authentication_error",
    "message": "Missing or invalid authentication token",
    "status_code": 401,
    "timestamp": "2026-01-27T10:00:00Z"
  }
}
```

**What to Check:**
- ✅ Status code is `401`
- ✅ Error has standardized format
- ✅ Error type is `authentication_error`

### 2.2 Test With Invalid Token (Should Fail)

**Request:**
```
Method: POST
URL: {{base_url}}/api/v1/chat
Headers:
  Authorization: Bearer invalid_token_12345
  Content-Type: application/json
Body (raw JSON):
{
  "message": "Test message",
  "context": {}
}
```

**Expected Response (401 Unauthorized):**
```json
{
  "error": {
    "type": "authentication_error",
    "message": "Invalid or expired token",
    "status_code": 401,
    "timestamp": "2026-01-27T10:00:00Z"
  }
}
```

**What to Check:**
- ✅ Status code is `401`
- ✅ Error message indicates invalid token

---

## Test 3: Successful Chat Request (Full End-to-End)

### 3.1 First Chat Message

**Request:**
```
Method: POST
URL: {{base_url}}/api/v1/chat
Headers:
  Authorization: Bearer {{auth_token}}
  X-Project-ID: {{project_id}}
  Content-Type: application/json
Body (raw JSON):
{
  "message": "Show me all customers",
  "context": {}
}
```

**Expected Response (200 OK):**
```json
{
  "message": "Show me all customers",
  "response": "Here are the SQL results...",
  "session_id": "session_abc123",
  "project_id": "test_project_001",
  "timestamp": "2026-01-27T10:00:00Z",
  "agent_type": "sql"
}
```

**What to Check:**

✅ **Status Code:** 200 OK

✅ **Response Body:**
- Has `response` field with agent's answer
- Has `session_id` (save this for next request!)
- Has `project_id` matching your header

✅ **Response Headers:**
- `X-Response-Time: 245.32ms` - Request duration
- `X-RateLimit-Limit-User: 100` - Your rate limit
- `X-RateLimit-Remaining-User: 99` - Remaining requests
- `X-RateLimit-Limit-Project: 50` - Project limit
- `X-RateLimit-Remaining-Project: 49` - Remaining for project

**Save for Next Request:**
- Copy the `session_id` from response
- You'll use it to continue the conversation

### 3.2 Follow-Up Message (Same Session)

**Request:**
```
Method: POST
URL: {{base_url}}/api/v1/chat
Headers:
  Authorization: Bearer {{auth_token}}
  X-Project-ID: {{project_id}}
  X-Session-ID: <paste_session_id_from_previous_response>
  Content-Type: application/json
Body (raw JSON):
{
  "message": "Show me the top 5 by revenue",
  "context": {}
}
```

**What to Check:**
- ✅ Same `session_id` in response (conversation continuity)
- ✅ Rate limit remaining decreased: `X-RateLimit-Remaining-User: 98`
- ✅ Response uses context from previous message

### 3.3 Different Project

**Request:**
```
Method: POST
URL: {{base_url}}/api/v1/chat
Headers:
  Authorization: Bearer {{auth_token}}
  X-Project-ID: different_project_002
  Content-Type: application/json
Body (raw JSON):
{
  "message": "What tables are available?",
  "context": {}
}
```

**What to Check:**
- ✅ New `session_id` (different from previous)
- ✅ New `project_id` in response
- ✅ Cannot access data from other project (RLS isolation)
- ✅ Separate rate limit counter for this project

---

## Test 4: Rate Limiting (Test Protection)

### 4.1 Test Rate Limiting

**Setup:**
1. Create a new request
2. Use Postman's **Collection Runner** or **Send** repeatedly

**Request:**
```
Method: POST
URL: {{base_url}}/api/v1/chat
Headers:
  Authorization: Bearer {{auth_token}}
  X-Project-ID: {{project_id}}
  Content-Type: application/json
Body (raw JSON):
{
  "message": "Test rate limit",
  "context": {}
}
```

**Steps:**
1. Click **Send** repeatedly (or use Collection Runner with 150 iterations)
2. Watch the `X-RateLimit-Remaining-User` header decrease
3. After 100 requests, you should get a 429 response

**Expected Response After Limit (429 Too Many Requests):**
```json
{
  "error": "rate_limit_exceeded",
  "message": "user rate limit exceeded: 100 requests per 60s",
  "limit_type": "user",
  "limit": 100,
  "window": 60,
  "retry_after": 42
}
```

**Response Headers:**
```
HTTP/1.1 429 Too Many Requests
Retry-After: 42
X-RateLimit-Limit: 100
X-RateLimit-Window: 60
```

**What to Check:**
- ✅ Status code is `429`
- ✅ `Retry-After` header tells you when to retry
- ✅ Error message is clear
- ✅ After waiting `retry_after` seconds, requests work again

---

## Test 5: Validation Errors

### 5.1 Missing Required Field

**Request:**
```
Method: POST
URL: {{base_url}}/api/v1/chat
Headers:
  Authorization: Bearer {{auth_token}}
  X-Project-ID: {{project_id}}
  Content-Type: application/json
Body (raw JSON):
{
  "context": {}
}
```
*Note: Missing required "message" field*

**Expected Response (422 Unprocessable Entity):**
```json
{
  "error": {
    "type": "validation_error",
    "message": "Request validation failed",
    "status_code": 422,
    "details": {
      "validation_errors": [
        {
          "field": "body -> message",
          "message": "field required",
          "type": "value_error.missing"
        }
      ]
    }
  }
}
```

**What to Check:**
- ✅ Status code is `422`
- ✅ Error type is `validation_error`
- ✅ Details show which field is missing

### 5.2 Invalid JSON

**Request:**
```
Method: POST
URL: {{base_url}}/api/v1/chat
Headers:
  Authorization: Bearer {{auth_token}}
  X-Project-ID: {{project_id}}
  Content-Type: application/json
Body (raw):
{invalid json here}
```

**Expected Response (422):**
- ✅ Status code is `422`
- ✅ Error indicates JSON parsing failed

---

## Test 6: Project Management

### 6.1 List User's Projects

**Request:**
```
Method: GET
URL: {{base_url}}/api/v1/projects
Headers:
  Authorization: Bearer {{auth_token}}
```

**Expected Response (200 OK):**
```json
{
  "projects": [
    {
      "project_id": "test_project_001",
      "owner_user_id": "user_123",
      "owner_email": "user@example.com",
      "created_at": "2026-01-27T09:00:00Z",
      "last_active_at": "2026-01-27T10:05:00Z",
      "metadata": {}
    }
  ],
  "total": 1
}
```

**What to Check:**
- ✅ Shows projects you've accessed via chat
- ✅ `last_active_at` updates when you use the project

### 6.2 Get Specific Project

**Request:**
```
Method: GET
URL: {{base_url}}/api/v1/projects/{{project_id}}
Headers:
  Authorization: Bearer {{auth_token}}
```

**Expected Response (200 OK):**
- ✅ Returns project details
- ✅ Shows metadata if any was set

### 6.3 Get Project Stats

**Request:**
```
Method: GET
URL: {{base_url}}/api/v1/projects/stats/summary
Headers:
  Authorization: Bearer {{auth_token}}
```

**Expected Response (200 OK):**
```json
{
  "total_projects": 2,
  "most_recent_project": "test_project_001",
  "oldest_project": "older_project_002",
  "user_id": "user_123",
  "user_email": "user@example.com"
}
```

---

## Test 7: Verify Metrics Are Tracked

### 7.1 Check Metrics After Requests

**Request:**
```
Method: GET
URL: {{base_url}}/health/metrics
```

**Expected Response:**
```json
{
  "status": "healthy",
  "timestamp": "2026-01-27T10:30:00Z",
  "metrics": {
    "uptime": {
      "seconds": 1920,
      "started_at": "2026-01-27T10:00:00Z"
    },
    "requests": {
      "total": 15,
      "avg_duration_ms": 245.3,
      "p95_duration_ms": 580.2,
      "p99_duration_ms": 892.1,
      "by_endpoint": {
        "/api/v1/chat": 10,
        "/health": 3,
        "/api/v1/projects": 2
      }
    },
    "cache": {
      "hits": 8,
      "misses": 2,
      "hit_rate": 80.0
    },
    "errors": {
      "total": 2,
      "rate": 13.33,
      "by_type": {
        "4xx": 2
      }
    },
    "mcp": {
      "total_calls": 5,
      "avg_duration_ms": 1250.5,
      "success_rate": 100.0,
      "by_action": {
        "GMAIL_FETCH_EMAILS": {
          "count": 3,
          "success_rate": 100.0,
          "avg_duration_ms": 1200.3
        }
      }
    },
    "active": {
      "users": 1,
      "projects": 2
    }
  }
}
```

**What to Check:**
- ✅ `requests.total` increased
- ✅ `avg_duration_ms` shows average response time
- ✅ `p95_duration_ms` and `p99_duration_ms` show latency percentiles
- ✅ `cache.hit_rate` shows token cache effectiveness
- ✅ `errors.rate` shows error percentage
- ✅ `by_endpoint` breaks down requests by endpoint
- ✅ `active.users` and `active.projects` track usage

---

## Test 8: Error Scenarios

### 8.1 Access Another User's Project

**Request:**
```
Method: GET
URL: {{base_url}}/api/v1/projects/someone_elses_project
Headers:
  Authorization: Bearer {{auth_token}}
```

**Expected Response (403 Forbidden):**
```json
{
  "error": {
    "type": "authorization_error",
    "message": "Access denied to project someone_elses_project",
    "status_code": 403
  }
}
```

**What to Check:**
- ✅ Status code is `403`
- ✅ Cannot access other user's projects (RLS working)

### 8.2 Non-Existent Endpoint

**Request:**
```
Method: GET
URL: {{base_url}}/api/v1/nonexistent
Headers:
  Authorization: Bearer {{auth_token}}
```

**Expected Response (404 Not Found):**
```json
{
  "error": {
    "type": "not_found",
    "message": "Not Found",
    "status_code": 404
  }
}
```

---

## Complete End-to-End Test Flow

### Full Test Sequence

**1. Check System Health**
```
GET /health
→ Expect: 200, status: "healthy"
```

**2. Test Authentication Failure**
```
POST /api/v1/chat (no auth)
→ Expect: 401, authentication_error
```

**3. First Chat Message (Create Project)**
```
POST /api/v1/chat
Headers: Authorization, X-Project-ID: new_project
Body: {"message": "Show customers"}
→ Expect: 200, response with session_id
→ Save: session_id
```

**4. Continue Conversation**
```
POST /api/v1/chat
Headers: Authorization, X-Project-ID, X-Session-ID
Body: {"message": "Show top 5"}
→ Expect: 200, same session_id
→ Check: Rate limit decreased
```

**5. List Projects**
```
GET /api/v1/projects
→ Expect: 200, contains new_project
```

**6. Get Project Details**
```
GET /api/v1/projects/new_project
→ Expect: 200, project details
```

**7. Test Rate Limiting**
```
POST /api/v1/chat (repeat 100+ times)
→ Expect: First 100 succeed (200)
→ Expect: 101st fails (429) with Retry-After
```

**8. Check Metrics**
```
GET /health/metrics
→ Expect: Shows all request stats
→ Check: total requests, avg duration, error rate
```

**9. Test Different Project**
```
POST /api/v1/chat
Headers: X-Project-ID: another_project
→ Expect: New session_id, separate project
→ Check: RLS isolation (can't see other project's data)
```

**10. Verify Headers**
```
Check every response for:
- X-Response-Time (performance)
- X-RateLimit-* (rate limiting)
```

---

## Postman Collection Setup

### Create Collection with Pre-request Script

**Collection Pre-request Script:**
```javascript
// Set timestamp for each request
pm.environment.set("timestamp", new Date().toISOString());

// Log request details
console.log("=== REQUEST ===");
console.log("URL:", pm.request.url.toString());
console.log("Method:", pm.request.method);
console.log("Timestamp:", pm.environment.get("timestamp"));
```

**Collection Test Script:**
```javascript
// Log response details
console.log("=== RESPONSE ===");
console.log("Status:", pm.response.code);
console.log("Response Time:", pm.response.responseTime + "ms");

// Check for rate limit headers
if (pm.response.headers.has("X-RateLimit-Limit-User")) {
    console.log("Rate Limit:",
        pm.response.headers.get("X-RateLimit-Remaining-User"),
        "/",
        pm.response.headers.get("X-RateLimit-Limit-User")
    );
}

// Check for response time header
if (pm.response.headers.has("X-Response-Time")) {
    console.log("Server Response Time:", pm.response.headers.get("X-Response-Time"));
}

// Auto-save session_id for next request
if (pm.response.json().session_id) {
    pm.environment.set("session_id", pm.response.json().session_id);
    console.log("Saved session_id:", pm.response.json().session_id);
}
```

---

## Monitoring Checklist

While testing, monitor:

### ✅ Authentication
- [ ] 401 without token
- [ ] 401 with invalid token
- [ ] 200 with valid token

### ✅ Chat Functionality
- [ ] Creates new session on first request
- [ ] Continues session with X-Session-ID header
- [ ] Creates/updates project automatically
- [ ] Returns agent response
- [ ] Maintains conversation context

### ✅ Rate Limiting
- [ ] Headers show remaining requests
- [ ] Returns 429 after limit
- [ ] Retry-After header present
- [ ] Separate limits for user/project

### ✅ Performance Tracking
- [ ] X-Response-Time header present
- [ ] Metrics endpoint shows stats
- [ ] Response times reasonable (<2s)

### ✅ Error Handling
- [ ] Standardized error format
- [ ] Appropriate status codes
- [ ] Clear error messages
- [ ] Request ID in errors (if implemented)

### ✅ Multi-Tenancy
- [ ] Different projects isolated
- [ ] Cannot access other user's projects
- [ ] RLS prevents data leakage
- [ ] Project list shows only user's projects

---

## Troubleshooting

### Issue: 401 with Valid Token

**Check:**
```bash
# Verify token is valid with OA Web
curl -X POST https://your-oa-web.com/oauth/validate \
  -H "Authorization: Bearer YOUR_TOKEN"

# Check if token cache is working
curl http://localhost:8000/health/cache
```

### Issue: No Rate Limit Headers

**Check:**
```bash
# Verify Redis is connected
redis-cli ping

# Check rate limiter health
curl http://localhost:8000/health/rate-limiter
```

### Issue: Slow Response Times

**Check:**
```bash
# Check metrics for bottlenecks
curl http://localhost:8000/health/metrics

# Check database health
curl http://localhost:8000/health/db
```

### Issue: 500 Internal Server Error

**Check:**
- Server logs for error details
- Health endpoint: `curl http://localhost:8000/health`
- Database connectivity
- Environment variables are set

---

## Export/Import Postman Collection

### Export Your Tests

1. In Postman, click on your collection
2. Click **...** (three dots)
3. Click **Export**
4. Choose **Collection v2.1**
5. Save as `OpenAnalyst_Phase3_Tests.json`

### Share with Team

Send the exported JSON file to your team. They can:
1. Click **Import** in Postman
2. Select the JSON file
3. Update environment variables with their values
4. Start testing!

---

## Success Criteria

Your implementation is working correctly if:

✅ All health checks return `healthy` or `degraded`
✅ Chat requests return 200 with agent responses
✅ Authentication rejects invalid tokens (401)
✅ Rate limiting returns 429 after limit
✅ Headers show rate limits and response times
✅ Metrics track all requests
✅ Different projects are isolated (RLS)
✅ Error responses follow standard format
✅ Projects are created automatically
✅ Session continuity works

---

## Next Steps

After successful Postman testing:

1. **Load Testing** - Use Postman Collection Runner with high iteration counts
2. **Staging Deployment** - Deploy to staging and repeat tests
3. **Production Deployment** - Follow DEPLOYMENT_GUIDE.md
4. **Monitoring Setup** - Configure alerts for errors, rate limits, latency

---

**Last Updated:** 2026-01-27
**Version:** 3.0.0
