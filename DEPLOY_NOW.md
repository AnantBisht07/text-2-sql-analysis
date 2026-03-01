# 🚀 Deploy Your Text-2-SQL App NOW

## ✅ Everything is Ready!

Your app has:
- ✅ SQL Agent with Knowledge Base (RAG)
- ✅ Training/Learning Pipeline
- ✅ Semantic Model
- ✅ Virtual Tables (MCP)
- ✅ Phase 3 Features (Rate limiting, Metrics, Health checks)
- ✅ Your existing .env file configured

---

## 🎯 Deploy in 3 Commands

### 1. Build Your App
```bash
docker-compose build text2sql-app
```

Expected output:
```
[+] Building ...
=> [text2sql-app] ...
=> exporting to image
✅ Successfully built text2sql-app
```

### 2. Start All Services
```bash
docker-compose up -d
```

Expected output:
```
[+] Running 4/4
✅ Container pgvector-1    Started
✅ Container redis-1       Started
✅ Container agent-os-1    Started
✅ Container text2sql-app  Started
```

### 3. Check Logs
```bash
docker-compose logs -f text2sql-app
```

Expected output:
```
🚀 OpenAnalyst Text-2-SQL Starting
✅ Phase 3 Features Active:
   - Rate Limiting ✅
   - Performance Metrics ✅
   - Error Handling ✅
   - Health Checks ✅
🧠 SQL Agent Components:
   - Knowledge Base (RAG) ✅
   - Semantic Model ✅
   - Virtual Tables (MCP) ✅
   - Learning Pipeline ✅
Application startup complete
Uvicorn running on http://0.0.0.0:8000
```

**Press Ctrl+C to exit logs**

---

## 🧪 Test Your Deployment

### Test 1: Health Check
```bash
curl http://localhost:8001/health
```

Expected:
```json
{
  "status": "healthy",
  "timestamp": "2026-01-27T...",
  "checks": {
    "service": {"status": "healthy"},
    "database": {"status": "healthy"},
    "cache": {"status": "healthy"}
  }
}
```

### Test 2: Check Docs
Open in browser:
```
http://localhost:8001/docs
```

You should see:
- ✅ `/health` endpoints
- ✅ `/api/v1/chat` endpoint
- ✅ `/api/v1/projects` endpoints

### Test 3: Chat Request (Postman)
```
POST http://localhost:8001/api/v1/chat

Headers:
Authorization: Bearer YOUR_OA_WEB_TOKEN
X-Project-ID: test-project-123
Content-Type: application/json

Body:
{
  "message": "Show me all customers ordered by revenue"
}
```

Expected Response:
```json
{
  "project_id": "test-project-123",
  "user_id": "your_user_id",
  "message": "Show me all customers ordered by revenue",
  "response": "...(SQL agent response with query results)...",
  "timestamp": "2026-01-27T...",
  "session_id": null
}
```

**Check Response Headers:**
```
X-Response-Time: 1245.32ms
X-RateLimit-Limit-User: 100
X-RateLimit-Remaining-User: 99
X-RateLimit-Limit-Project: 50
X-RateLimit-Remaining-Project: 49
```

---

## 📊 Your Services

| Service | Port | URL | Purpose |
|---------|------|-----|---------|
| **Text-2-SQL** ⭐ | 8001 | http://localhost:8001 | Your app with everything |
| AgentOS | 8000 | http://localhost:8000 | Original (if needed) |
| PostgreSQL | 5433 | localhost:5433 | Database |
| Redis | 6380 | localhost:6380 | Cache |

---

## 🔍 Verify Components Work

### 1. Knowledge Base (RAG)
Your agent automatically searches the knowledge base before generating queries!

Check it:
```bash
docker exec -it pgvector-1 psql -U ai -d ai -c "SELECT COUNT(*) FROM ai.sql_agent_knowledge;"
```

### 2. Metrics Tracking
```bash
curl http://localhost:8001/health/metrics
```

Should show:
- Request count
- Average response time
- Cache hit rate
- MCP call stats

### 3. Rate Limiting
Make 100+ requests rapidly (use Postman Collection Runner)

Expected: After 100 requests → `429 Too Many Requests`

### 4. Learning Pipeline
After successful queries, agent saves them:
```bash
docker exec -it pgvector-1 psql -U ai -d ai -c "
SELECT name, created_at
FROM ai.sql_agent_knowledge
ORDER BY created_at DESC
LIMIT 5;
"
```

---

## 🎯 Full Test Flow (5 Minutes)

### Step 1: Health Check (30 seconds)
```bash
curl http://localhost:8001/health
curl http://localhost:8001/health/db
curl http://localhost:8001/health/metrics
```

All should return `200 OK` with `"status": "healthy"`

### Step 2: First Chat Request (1 minute)
In Postman:
```
POST http://localhost:8001/api/v1/chat
Headers: Authorization + X-Project-ID
Body: {"message": "Show me all customers"}
```

✅ Check response has: `project_id`, `user_id`, `response`
✅ Check headers have: `X-Response-Time`, `X-RateLimit-*`

### Step 3: Continue Conversation (1 minute)
Copy `session_id` from previous response:
```
POST http://localhost:8001/api/v1/chat
Headers: Authorization + X-Project-ID + X-Session-ID
Body: {"message": "Show me the top 5 by revenue"}
```

✅ Same `session_id` → Conversation continuity works!

### Step 4: Test Virtual Tables (1 minute)
```
POST http://localhost:8001/api/v1/chat
Body: {"message": "Show me my latest 5 emails"}
```

✅ Agent detects "emails" → calls MCP → returns results

### Step 5: Check Metrics (30 seconds)
```bash
curl http://localhost:8001/health/metrics
```

✅ Should show your requests tracked!

### Step 6: Test Rate Limiting (1 minute)
In Postman Collection Runner:
- Run 150 iterations rapidly
- Expected: First 100 succeed, rest get 429

---

## 🐛 If Something Goes Wrong

### Container Won't Start
```bash
# Check logs
docker-compose logs text2sql-app

# Common issues:
# 1. Port 8001 in use → Change in docker-compose.yml
# 2. Missing dependencies → Check requirements.txt
# 3. .env variables → Check they're set
```

### Can't Connect to Database
```bash
# Check PostgreSQL
docker-compose logs pgvector-1

# Test connection
docker exec -it pgvector-1 psql -U ai -d ai -c "SELECT 1;"
```

### Redis Connection Issues
```bash
# Check Redis
docker-compose logs redis-1

# Test
docker exec -it redis-1 redis-cli ping
```

### 404 on Chat Endpoint
```bash
# Rebuild
docker-compose build text2sql-app
docker-compose up -d text2sql-app

# Check if main.py is loaded
docker-compose logs text2sql-app | grep "OpenAnalyst"
```

---

## 📋 Quick Reference

### View Logs
```bash
# All services
docker-compose logs -f

# Just your app
docker-compose logs -f text2sql-app

# Last 50 lines
docker-compose logs --tail=50 text2sql-app
```

### Restart Services
```bash
# Restart your app only
docker-compose restart text2sql-app

# Restart all
docker-compose restart
```

### Stop Services
```bash
# Stop all (keeps data)
docker-compose stop

# Stop and remove (keeps data)
docker-compose down

# Remove everything including data (CAUTION!)
docker-compose down -v
```

### Rebuild After Code Changes
```bash
docker-compose build text2sql-app
docker-compose up -d text2sql-app
```

---

## ✅ Success Checklist

After deployment, verify:

- [ ] `docker-compose ps` shows 4 containers running
- [ ] `curl http://localhost:8001/health` returns healthy
- [ ] `http://localhost:8001/docs` loads in browser
- [ ] Chat endpoint returns 401 without token (auth works)
- [ ] Chat endpoint returns 200 with valid token
- [ ] Response headers include `X-Response-Time` and `X-RateLimit-*`
- [ ] Metrics endpoint shows request stats
- [ ] Knowledge base has entries (check with psql)
- [ ] Rate limiting returns 429 after limit
- [ ] Logs show "✅ Phase 3 Features Active"

---

## 🎉 You're Live!

**Your Text-2-SQL app with ALL components is now running:**

✅ SQL Agent
✅ Knowledge Base (RAG)
✅ Learning Pipeline
✅ Semantic Model
✅ Virtual Tables (MCP)
✅ Rate Limiting
✅ Metrics
✅ Health Checks
✅ Multi-tenant Isolation

**Use it at:** `http://localhost:8001/api/v1/chat`

**Monitor it at:** `http://localhost:8001/health/metrics`

**Document it at:** `http://localhost:8001/docs`

---

## 📚 Documentation

- **[ARCHITECTURE_SUMMARY.md](ARCHITECTURE_SUMMARY.md)** - Complete component overview
- **[DOCKER_SETUP.md](DOCKER_SETUP.md)** - Detailed Docker guide
- **[POSTMAN_TESTING_GUIDE.md](POSTMAN_TESTING_GUIDE.md)** - Complete testing guide
- **[POSTMAN_QUICK_REFERENCE.md](POSTMAN_QUICK_REFERENCE.md)** - Quick API reference
- **[DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)** - Production deployment

---

**Ready? Run these 3 commands now! 🚀**

```bash
docker-compose build text2sql-app
docker-compose up -d
docker-compose logs -f text2sql-app
```
