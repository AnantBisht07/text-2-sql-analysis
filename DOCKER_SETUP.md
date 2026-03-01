# Docker Setup - Dual Container Configuration

This setup runs **both** AgentOS and Text-2-SQL app in parallel.

## 🐳 Services

| Service | Port | Purpose |
|---------|------|---------|
| **agent-os-1** | 8000 | Agno AgentOS (original) |
| **text2sql-app** | 8001 | Your Text-2-SQL with Phase 3 |
| **pgvector-1** | 5433 | PostgreSQL database (shared) |
| **redis-1** | 6380 | Redis cache (shared) |

---

## 🚀 Quick Start

### 1. Create .env File

```bash
# Copy the example
cp .env.example .env

# Edit with your values
nano .env  # or your preferred editor
```

**Required values:**
- `POSTGRES_PASSWORD` - Database password
- `REDIS_PASSWORD` - Redis password
- `OA_WEB_URL` - Your OA Web URL
- `OA_WEB_API_KEY` - Your OA Web API key

### 2. Build and Start

```bash
# Build the new text2sql-app container
docker-compose build text2sql-app

# Start all services
docker-compose up -d

# Check logs
docker-compose logs -f text2sql-app
```

### 3. Verify Services

```bash
# Check all containers are running
docker-compose ps

# Test AgentOS (port 8000)
curl http://localhost:8000/health

# Test Text-2-SQL app (port 8001)
curl http://localhost:8001/health
```

---

## 🎯 Testing with Postman

### AgentOS Endpoints (Port 8000)

```
Base URL: http://localhost:8000

GET  /health
GET  /docs
POST /agents/{agent_id}/runs
GET  /sessions
```

### Text-2-SQL App Endpoints (Port 8001)

```
Base URL: http://localhost:8001

GET  /health                    → Health check with all components
GET  /health/db                 → Database + RLS status
GET  /health/metrics            → Performance metrics
POST /api/v1/chat               → Main chat endpoint (Phase 3)
GET  /api/v1/projects           → List projects
GET  /docs                      → Interactive API docs
```

---

## 📋 Test Your Text-2-SQL App (Port 8001)

### 1. Health Check
```
GET http://localhost:8001/health
```

Expected:
```json
{
  "status": "healthy",
  "timestamp": "2026-01-27T...",
  "checks": {
    "service": {"status": "healthy"},
    "database": {"status": "healthy"},
    "cache": {"status": "healthy"},
    "rate_limiter": {"status": "healthy"}
  }
}
```

### 2. Chat Request
```
POST http://localhost:8001/api/v1/chat

Headers:
Authorization: Bearer YOUR_TOKEN
X-Project-ID: test-project-123
Content-Type: application/json

Body:
{
  "message": "Show me all customers",
  "context": {}
}
```

Expected:
```json
{
  "message": "Show me all customers",
  "response": "...(agent response)...",
  "session_id": "session_abc123",
  "project_id": "test-project-123",
  "timestamp": "2026-01-27T..."
}
```

**Check Response Headers:**
- `X-Response-Time: 245.32ms`
- `X-RateLimit-Limit-User: 100`
- `X-RateLimit-Remaining-User: 99`

### 3. Check Metrics
```
GET http://localhost:8001/health/metrics
```

See request stats, cache hit rate, error rate, etc.

---

## 🔧 Common Commands

### View Logs
```bash
# Text-2-SQL app logs
docker-compose logs -f text2sql-app

# AgentOS logs
docker-compose logs -f agent-os-1

# All services
docker-compose logs -f
```

### Restart Services
```bash
# Restart just Text-2-SQL app
docker-compose restart text2sql-app

# Restart all
docker-compose restart
```

### Rebuild After Code Changes
```bash
# Rebuild Text-2-SQL app
docker-compose build text2sql-app

# Restart with new build
docker-compose up -d text2sql-app

# Or rebuild and restart in one command
docker-compose up -d --build text2sql-app
```

### Stop Services
```bash
# Stop all
docker-compose down

# Stop but keep data
docker-compose stop

# Stop and remove volumes (CAUTION: deletes data!)
docker-compose down -v
```

---

## 🐛 Troubleshooting

### Text-2-SQL App Not Starting

**Check logs:**
```bash
docker-compose logs text2sql-app
```

**Common issues:**
- Missing environment variables (check .env)
- Database not ready (wait for healthcheck)
- Port 8001 already in use

### Can't Connect to Database

**Check PostgreSQL:**
```bash
# Check if running
docker-compose ps pgvector-1

# Test connection
docker-compose exec pgvector-1 psql -U openanalyst -d openanalyst -c "SELECT 1;"
```

### Redis Connection Issues

**Check Redis:**
```bash
# Check if running
docker-compose ps redis-1

# Test connection
docker-compose exec redis-1 redis-cli -a YOUR_PASSWORD ping
```

### Port Conflicts

**If port 8001 is already in use:**

Edit `docker-compose.yml`:
```yaml
text2sql-app:
  ports:
    - "8002:8000"  # Use different port
```

Then use `http://localhost:8002` instead.

---

## 📊 Architecture

```
┌─────────────────────────────────────────────┐
│  Host Machine                               │
│                                             │
│  ┌─────────────┐      ┌─────────────┐     │
│  │ AgentOS     │      │ Text-2-SQL  │     │
│  │ Port: 8000  │      │ Port: 8001  │     │
│  └──────┬──────┘      └──────┬──────┘     │
│         │                    │             │
│         │      ┌─────────────┤             │
│         │      │             │             │
│         ▼      ▼             ▼             │
│  ┌──────────────────┐ ┌──────────────┐    │
│  │  PostgreSQL      │ │   Redis      │    │
│  │  Port: 5433      │ │   Port: 6380 │    │
│  └──────────────────┘ └──────────────┘    │
│                                             │
└─────────────────────────────────────────────┘
```

**Both apps share:**
- PostgreSQL database (pgvector-1)
- Redis cache (redis-1)

**But have separate:**
- Application code
- API endpoints
- Port numbers

---

## ✅ Success Checklist

- [ ] All 4 containers running: `docker-compose ps`
- [ ] AgentOS health: `curl http://localhost:8000/health`
- [ ] Text-2-SQL health: `curl http://localhost:8001/health`
- [ ] Text-2-SQL docs: `http://localhost:8001/docs`
- [ ] Chat endpoint works: `POST http://localhost:8001/api/v1/chat`
- [ ] Rate limiting active (check response headers)
- [ ] Metrics tracked: `GET http://localhost:8001/health/metrics`

---

## 🎯 Summary

**Two separate applications:**

1. **AgentOS** (`http://localhost:8000`)
   - General agent framework
   - Existing functionality
   - Use for agent operations

2. **Text-2-SQL App** (`http://localhost:8001`)
   - Custom Text-2-SQL application
   - Phase 3 features (rate limiting, metrics, health checks)
   - Use for SQL query generation with `/api/v1/chat`

**Shared infrastructure:**
- PostgreSQL (port 5433)
- Redis (port 6380)

---

**Ready to test!** 🚀

Use **port 8001** for your Text-2-SQL app with Phase 3 features.
Use **port 8000** for AgentOS if you need it.
