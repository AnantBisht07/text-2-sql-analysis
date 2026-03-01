# Postman Quick Reference - Phase 3 Testing

Quick reference for testing with Postman.

---

## 🚀 Quick Start

### 1. Start Server
```bash
uvicorn main:app --reload --port 8000
```

### 2. Set Environment Variables in Postman

| Variable | Value |
|----------|-------|
| `base_url` | `http://localhost:8000` |
| `auth_token` | Your OA Web token |
| `project_id` | `test_project_001` |

---

## 📋 Essential Tests (Copy & Paste)

### ✅ Test 1: Health Check
```
GET {{base_url}}/health
```
**Expected:** `200 OK`, `status: "healthy"`

---

### ✅ Test 2: Chat (Main Endpoint)
```
POST {{base_url}}/api/v1/chat

Headers:
Authorization: Bearer {{auth_token}}
X-Project-ID: {{project_id}}
Content-Type: application/json

Body:
{
  "message": "Show me all customers",
  "context": {}
}
```

**Expected:**
- `200 OK`
- Response has `session_id`, `response`, `project_id`
- Headers: `X-Response-Time`, `X-RateLimit-*`

**Save the `session_id` from response!**

---

### ✅ Test 3: Continue Chat (Same Session)
```
POST {{base_url}}/api/v1/chat

Headers:
Authorization: Bearer {{auth_token}}
X-Project-ID: {{project_id}}
X-Session-ID: <paste_session_id_here>
Content-Type: application/json

Body:
{
  "message": "Show me the top 5 by revenue",
  "context": {}
}
```

**Expected:** Same `session_id` in response

---

### ✅ Test 4: List Projects
```
GET {{base_url}}/api/v1/projects

Headers:
Authorization: Bearer {{auth_token}}
```

**Expected:** List of your projects

---

### ✅ Test 5: Get Metrics
```
GET {{base_url}}/health/metrics
```

**Check:** Request count, avg duration, p95/p99, cache hit rate

---

### ✅ Test 6: Rate Limiting
```
POST {{base_url}}/api/v1/chat
(Send 100+ times rapidly)
```

**Expected:** After 100 requests → `429 Too Many Requests`

---

## 🔍 What to Check in Every Response

### Response Headers
```
✅ X-Response-Time: 245.32ms
✅ X-RateLimit-Limit-User: 100
✅ X-RateLimit-Remaining-User: 99
✅ X-RateLimit-Limit-Project: 50
✅ X-RateLimit-Remaining-Project: 49
```

### Response Body (Success)
```json
{
  "message": "Your message",
  "response": "Agent's response",
  "session_id": "abc123",
  "project_id": "test_project_001",
  "timestamp": "2026-01-27T10:00:00Z"
}
```

### Response Body (Error)
```json
{
  "error": {
    "type": "authentication_error",
    "message": "Clear error message",
    "status_code": 401,
    "timestamp": "2026-01-27T10:00:00Z"
  }
}
```

---

## 🎯 Complete Test Sequence (5 Minutes)

**1. Health Check**
```
GET /health → 200, healthy
```

**2. Chat Without Auth** (Should Fail)
```
POST /api/v1/chat (no headers) → 401
```

**3. First Chat Message**
```
POST /api/v1/chat
+ Headers: Auth, Project-ID
+ Body: {"message": "test"}
→ 200, save session_id
```

**4. Continue Chat**
```
POST /api/v1/chat
+ Headers: Auth, Project-ID, Session-ID
+ Body: {"message": "follow up"}
→ 200, same session_id
```

**5. List Projects**
```
GET /api/v1/projects → 200, see your project
```

**6. Check Metrics**
```
GET /health/metrics → See request stats
```

**7. Test Rate Limit** (Optional)
```
POST /api/v1/chat (100+ times) → 429
```

---

## 💡 Postman Tips

### Auto-Save Session ID

Add this to Collection **Tests** tab:
```javascript
if (pm.response.json().session_id) {
    pm.environment.set("session_id", pm.response.json().session_id);
}
```

Then use `{{session_id}}` in X-Session-ID header!

### Monitor Rate Limits

Add this to Collection **Tests** tab:
```javascript
if (pm.response.headers.has("X-RateLimit-Remaining-User")) {
    console.log("Remaining:",
        pm.response.headers.get("X-RateLimit-Remaining-User")
    );
}
```

---

## 🐛 Common Issues

| Issue | Check |
|-------|-------|
| 401 Unauthorized | Valid token? Set in environment? |
| 429 Too Many Requests | Wait `Retry-After` seconds |
| 500 Internal Error | Check server logs, health endpoint |
| No response headers | Server running? Middleware configured? |
| Slow responses | Check `/health/metrics` for bottlenecks |

---

## 📊 Success Checklist

- [ ] Health check returns `healthy`
- [ ] Chat works with auth token
- [ ] Session continuity works
- [ ] Projects auto-created
- [ ] Rate limiting returns 429 after limit
- [ ] Headers show `X-Response-Time` and `X-RateLimit-*`
- [ ] Metrics track requests
- [ ] Errors have standard format
- [ ] Different projects isolated

---

## 🎓 Response Code Reference

| Code | Meaning | What to Check |
|------|---------|---------------|
| 200 | Success | Request worked perfectly |
| 401 | Unauthorized | Check auth token |
| 403 | Forbidden | Can't access this project (RLS) |
| 404 | Not Found | Check URL/endpoint |
| 422 | Validation Error | Check request body format |
| 429 | Rate Limited | Wait, then retry |
| 500 | Server Error | Check server logs/health |

---

## 📦 All Endpoints

### Health
```
GET  /health                    → Overall health
GET  /health/service            → Service status
GET  /health/db                 → Database + RLS
GET  /health/cache              → Redis cache
GET  /health/rate-limiter       → Rate limiter
GET  /health/auth               → Auth system
GET  /health/metrics            → Performance metrics
```

### Chat
```
POST /api/v1/chat               → Main chat endpoint
```

### Projects
```
GET    /api/v1/projects         → List user's projects
GET    /api/v1/projects/{id}    → Get project details
DELETE /api/v1/projects/{id}    → Delete project
PATCH  /api/v1/projects/{id}/metadata → Update metadata
GET    /api/v1/projects/stats/summary → Project stats
```

---

## 🔥 Quick Load Test

### Using Collection Runner

1. Create chat request in collection
2. Click **Run Collection**
3. Set **Iterations: 150**
4. Set **Delay: 100ms**
5. Click **Run**
6. Watch for 429 responses after ~100 requests

---

## 📝 Notes

- **Token Cache:** First auth is slow, subsequent are fast (cached)
- **Rate Limits:** Reset after window (60s default)
- **Projects:** Auto-created on first chat request
- **Sessions:** Track conversation context
- **RLS:** Projects isolated - can't see other user's data
- **Metrics:** Real-time, check `/health/metrics` anytime

---

**For detailed guide, see:** [POSTMAN_TESTING_GUIDE.md](POSTMAN_TESTING_GUIDE.md)
