# Production Deployment Guide

## Overview

This guide covers deploying the Text-2-SQL OpenAnalyst application to production with authentication, multi-tenant project isolation, rate limiting, error handling, and performance monitoring.

**Architecture:**
- FastAPI backend with async support
- PostgreSQL database with Row-Level Security (RLS)
- Redis for caching and rate limiting
- OAuth 2.0 authentication via OA Web
- ComposeIO Gateway for MCP integrations

---

## Prerequisites

### Required Services

1. **PostgreSQL 13+**
   - Must support Row-Level Security (RLS)
   - Recommended: Managed service (AWS RDS, Google Cloud SQL, etc.)

2. **Redis 6+**
   - Used for token caching and rate limiting
   - Recommended: Managed service (AWS ElastiCache, Redis Cloud, etc.)

3. **OA Web Instance**
   - OAuth 2.0 authentication provider
   - Must be accessible from application server

4. **ComposeIO Gateway** (Optional)
   - Required for MCP integrations (Gmail, Slack, etc.)
   - Can be deployed separately or skipped for SQL-only mode

### System Requirements

- **CPU:** 2+ cores (4+ recommended for production)
- **RAM:** 4GB minimum (8GB+ recommended)
- **Storage:** 20GB minimum
- **Python:** 3.9 or higher
- **OS:** Linux (Ubuntu 20.04+, Debian 11+) or macOS

---

## Environment Variables

### Required Variables

```bash
# Database Configuration
DATABASE_URL=postgresql://user:password@host:5432/dbname

# Authentication (OA Web)
OA_WEB_URL=https://your-oa-web-instance.com
OA_WEB_API_KEY=your_oa_web_api_key

# Redis (Caching & Rate Limiting)
REDIS_URL=redis://localhost:6379/0

# Application Settings
AGNO_ENV=production
APP_VERSION=3.0.0
```

### Optional Variables

```bash
# Rate Limiting
RATE_LIMIT_USER=100        # Requests per user per minute (default: 100)
RATE_LIMIT_PROJECT=50      # Requests per project per minute (default: 50)

# MCP Integration (Optional)
COMPOSE_IO_GATEWAY_URL=https://your-compose-gateway.com
COMPOSE_IO_API_KEY=your_compose_io_api_key

# Debug Mode (DO NOT enable in production)
AGNO_DEBUG=false           # Set to true only for debugging

# Logging
LOG_LEVEL=INFO            # DEBUG, INFO, WARNING, ERROR, CRITICAL

# CORS (if needed for web clients)
ALLOWED_ORIGINS=https://your-frontend.com,https://another-frontend.com
```

### Security Best Practices

1. **Never commit secrets to version control**
   - Use `.env` files (add to `.gitignore`)
   - Use secret management services (AWS Secrets Manager, HashiCorp Vault, etc.)

2. **Rotate credentials regularly**
   - Database passwords: Every 90 days
   - API keys: Every 180 days
   - OAuth tokens: Automatic via OA Web

3. **Use strong passwords**
   - Minimum 16 characters
   - Mix of uppercase, lowercase, numbers, symbols
   - Use password managers or generated secrets

---

## Database Setup

### 1. Create Database

```bash
# Connect to PostgreSQL
psql -h your-db-host -U postgres

# Create database
CREATE DATABASE openanalyst_prod;

# Create application user
CREATE USER openanalyst WITH PASSWORD 'your_secure_password';

# Grant privileges
GRANT ALL PRIVILEGES ON DATABASE openanalyst_prod TO openanalyst;
```

### 2. Run Migrations

```bash
# Set DATABASE_URL
export DATABASE_URL=postgresql://openanalyst:password@host:5432/openanalyst_prod

# Run migration script
python scripts/migrate.py
```

### 3. Verify RLS Policies

```bash
# Check RLS policies
python scripts/verify_rls.py

# Expected output:
# ✅ RLS enabled on ai.projects
# ✅ RLS enabled on ai.sessions
# ✅ RLS enabled on ai.agent_knowledge
# ✅ All policies created successfully
```

### 4. Database Performance Tuning

```sql
-- Add indexes for common queries
CREATE INDEX CONCURRENTLY idx_projects_owner ON ai.projects(owner_user_id);
CREATE INDEX CONCURRENTLY idx_sessions_project ON ai.sessions(project_id);
CREATE INDEX CONCURRENTLY idx_knowledge_project ON ai.agent_knowledge(project_id);

-- Update table statistics
ANALYZE ai.projects;
ANALYZE ai.sessions;
ANALYZE ai.agent_knowledge;

-- Check query performance
EXPLAIN ANALYZE SELECT * FROM ai.projects WHERE owner_user_id = 'test_user';
```

---

## Redis Setup

### 1. Install Redis (if self-hosting)

```bash
# Ubuntu/Debian
sudo apt-get update
sudo apt-get install redis-server

# Start Redis
sudo systemctl start redis
sudo systemctl enable redis

# Verify
redis-cli ping
# Expected: PONG
```

### 2. Configure Redis

```bash
# Edit /etc/redis/redis.conf

# Set password
requirepass your_secure_redis_password

# Set max memory policy (recommended for cache)
maxmemory 2gb
maxmemory-policy allkeys-lru

# Enable persistence (optional)
save 900 1
save 300 10
save 60 10000

# Restart Redis
sudo systemctl restart redis
```

### 3. Test Redis Connection

```bash
# With password
redis-cli -a your_secure_redis_password ping

# Test set/get
redis-cli -a your_password
> SET test_key "test_value"
> GET test_key
> DEL test_key
```

---

## Application Deployment

### Option 1: Docker Deployment (Recommended)

#### 1. Create Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Create non-root user
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Run application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

#### 2. Create docker-compose.yml

```yaml
version: '3.8'

services:
  app:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=${DATABASE_URL}
      - REDIS_URL=redis://redis:6379/0
      - OA_WEB_URL=${OA_WEB_URL}
      - OA_WEB_API_KEY=${OA_WEB_API_KEY}
      - AGNO_ENV=production
    depends_on:
      - redis
    restart: unless-stopped
    networks:
      - app-network

  redis:
    image: redis:7-alpine
    command: redis-server --requirepass ${REDIS_PASSWORD}
    ports:
      - "6379:6379"
    volumes:
      - redis-data:/data
    restart: unless-stopped
    networks:
      - app-network

networks:
  app-network:
    driver: bridge

volumes:
  redis-data:
```

#### 3. Deploy

```bash
# Build image
docker-compose build

# Start services
docker-compose up -d

# View logs
docker-compose logs -f app

# Check health
curl http://localhost:8000/health
```

### Option 2: Manual Deployment

#### 1. Install Dependencies

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install requirements
pip install -r requirements.txt
```

#### 2. Configure Systemd Service

Create `/etc/systemd/system/openanalyst.service`:

```ini
[Unit]
Description=OpenAnalyst Text-2-SQL Service
After=network.target postgresql.service redis.service

[Service]
Type=notify
User=openanalyst
Group=openanalyst
WorkingDirectory=/opt/openanalyst
Environment="PATH=/opt/openanalyst/venv/bin"
EnvironmentFile=/opt/openanalyst/.env
ExecStart=/opt/openanalyst/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
Restart=on-failure
RestartSec=5s

[Install]
WantedBy=multi-user.target
```

#### 3. Start Service

```bash
# Reload systemd
sudo systemctl daemon-reload

# Enable service
sudo systemctl enable openanalyst

# Start service
sudo systemctl start openanalyst

# Check status
sudo systemctl status openanalyst

# View logs
sudo journalctl -u openanalyst -f
```

### Option 3: Kubernetes Deployment

#### deployment.yaml

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: openanalyst
  labels:
    app: openanalyst
spec:
  replicas: 3
  selector:
    matchLabels:
      app: openanalyst
  template:
    metadata:
      labels:
        app: openanalyst
    spec:
      containers:
      - name: openanalyst
        image: your-registry/openanalyst:latest
        ports:
        - containerPort: 8000
        env:
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: openanalyst-secrets
              key: database-url
        - name: REDIS_URL
          value: redis://redis-service:6379/0
        - name: OA_WEB_URL
          valueFrom:
            configMapKeyRef:
              name: openanalyst-config
              key: oa-web-url
        - name: AGNO_ENV
          value: production
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health/service
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
        resources:
          requests:
            memory: "512Mi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "2000m"
---
apiVersion: v1
kind: Service
metadata:
  name: openanalyst-service
spec:
  selector:
    app: openanalyst
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8000
  type: LoadBalancer
```

---

## Nginx Reverse Proxy (Optional)

### Configuration

Create `/etc/nginx/sites-available/openanalyst`:

```nginx
upstream openanalyst {
    least_conn;
    server 127.0.0.1:8000;
}

server {
    listen 80;
    server_name your-domain.com;

    # Redirect to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    # SSL Configuration
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    # Security Headers
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;

    # Logging
    access_log /var/log/nginx/openanalyst-access.log;
    error_log /var/log/nginx/openanalyst-error.log;

    # Proxy settings
    location / {
        proxy_pass http://openanalyst;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;

        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;

        # Buffer settings
        proxy_buffering on;
        proxy_buffer_size 4k;
        proxy_buffers 8 4k;
    }

    # Health check endpoint (bypass auth)
    location /health {
        proxy_pass http://openanalyst/health;
        access_log off;
    }
}
```

Enable and restart:

```bash
sudo ln -s /etc/nginx/sites-available/openanalyst /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

---

## Post-Deployment Checklist

### 1. Verify Health Endpoints

```bash
# Overall health
curl https://your-domain.com/health

# Individual components
curl https://your-domain.com/health/db
curl https://your-domain.com/health/cache
curl https://your-domain.com/health/auth
curl https://your-domain.com/health/rate-limiter
```

### 2. Test Authentication

```bash
# Get token from OA Web
curl -X POST https://your-oa-web.com/oauth/token \
  -H "Content-Type: application/json" \
  -d '{"username":"test@example.com","password":"password"}'

# Test authenticated request
curl https://your-domain.com/api/v1/projects \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### 3. Verify Rate Limiting

```bash
# Make multiple requests quickly
for i in {1..10}; do
  curl -i https://your-domain.com/api/v1/projects \
    -H "Authorization: Bearer YOUR_TOKEN"
done

# Should see 429 responses with Retry-After header
```

### 4. Test Project Isolation

```bash
# Create project as User A
curl -X POST https://your-domain.com/api/v1/chat \
  -H "Authorization: Bearer USER_A_TOKEN" \
  -H "X-Project-ID: project_a" \
  -d '{"message":"test"}'

# Try to access as User B (should fail)
curl https://your-domain.com/api/v1/projects/project_a \
  -H "Authorization: Bearer USER_B_TOKEN"
# Expected: 403 Forbidden
```

### 5. Monitor Metrics

```bash
# Get metrics
curl https://your-domain.com/health/metrics

# Check for:
# - Request duration (avg, p95, p99)
# - Cache hit rate
# - Error rate
# - Active users/projects
```

---

## Monitoring and Observability

### Application Logs

#### Docker

```bash
# View logs
docker-compose logs -f app

# Filter errors
docker-compose logs app | grep ERROR

# Export logs
docker-compose logs app > app.log
```

#### Systemd

```bash
# View logs
sudo journalctl -u openanalyst -f

# Filter by priority
sudo journalctl -u openanalyst -p err

# Export logs
sudo journalctl -u openanalyst --since "1 hour ago" > app.log
```

### Metrics Collection

#### Prometheus Integration (Optional)

Install `prometheus-fastapi-instrumentator`:

```bash
pip install prometheus-fastapi-instrumentator
```

Add to `main.py`:

```python
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI()

# Instrument app
Instrumentator().instrument(app).expose(app)
```

Access metrics: `http://your-domain.com/metrics`

#### Grafana Dashboard

Import dashboard JSON from `monitoring/grafana-dashboard.json` (create this with your metrics)

### Alerts

Set up alerts for:
- **Error rate > 5%**: High error rate
- **Response time p95 > 2s**: Slow responses
- **Cache hit rate < 70%**: Cache not effective
- **Database connection failures**: Critical issue
- **Rate limit exceeded > 100/min**: Possible abuse

---

## Troubleshooting

### Issue: Database Connection Fails

**Symptoms:**
- Health check `/health/db` returns unhealthy
- Logs show "connection refused" or "timeout"

**Solutions:**
```bash
# 1. Verify DATABASE_URL is correct
echo $DATABASE_URL

# 2. Test direct connection
psql "$DATABASE_URL"

# 3. Check network connectivity
ping your-db-host
telnet your-db-host 5432

# 4. Verify credentials
# Ensure user exists and has privileges

# 5. Check PostgreSQL logs
sudo tail -f /var/log/postgresql/postgresql-13-main.log
```

### Issue: Redis Connection Fails

**Symptoms:**
- Rate limiting shows "degraded"
- Cache shows "unavailable"
- Logs show Redis connection errors

**Solutions:**
```bash
# 1. Verify REDIS_URL
echo $REDIS_URL

# 2. Test Redis connection
redis-cli -u $REDIS_URL ping

# 3. Check Redis is running
sudo systemctl status redis

# 4. Verify firewall rules
sudo ufw status | grep 6379

# 5. Check Redis logs
sudo tail -f /var/log/redis/redis-server.log
```

### Issue: Authentication Fails

**Symptoms:**
- 401 Unauthorized responses
- Health check `/health/auth` fails
- Logs show "Invalid token" or "OA Web unreachable"

**Solutions:**
```bash
# 1. Verify OA_WEB_URL is accessible
curl $OA_WEB_URL/health

# 2. Test token validation manually
curl -X POST $OA_WEB_URL/oauth/validate \
  -H "Authorization: Bearer YOUR_TOKEN"

# 3. Check token cache
redis-cli -u $REDIS_URL KEYS "token_cache:*"

# 4. Clear token cache if stale
redis-cli -u $REDIS_URL FLUSHDB

# 5. Verify OA_WEB_API_KEY is correct
```

### Issue: High Memory Usage

**Symptoms:**
- Application consuming > 2GB RAM
- OOM (Out of Memory) errors
- System becomes unresponsive

**Solutions:**
```bash
# 1. Check memory usage
ps aux | grep uvicorn

# 2. Reduce worker count
# In systemd service or docker-compose:
# --workers 2  (instead of 4)

# 3. Limit metrics collection
# In middleware/metrics.py:
# deque(maxlen=500)  # Instead of 1000

# 4. Enable Redis for metrics storage
export REDIS_URL=redis://localhost:6379/0

# 5. Monitor with top
top -p $(pgrep uvicorn)
```

### Issue: Slow Queries

**Symptoms:**
- Response times > 2s
- High p95/p99 latencies
- Database CPU spikes

**Solutions:**
```sql
-- 1. Find slow queries
SELECT pid, now() - query_start as duration, query
FROM pg_stat_activity
WHERE state = 'active' AND now() - query_start > interval '2 seconds';

-- 2. Analyze query plans
EXPLAIN ANALYZE SELECT * FROM ai.projects WHERE owner_user_id = 'user123';

-- 3. Add missing indexes
CREATE INDEX CONCURRENTLY idx_projects_owner ON ai.projects(owner_user_id);

-- 4. Update statistics
ANALYZE ai.projects;

-- 5. Check for table bloat
SELECT schemaname, tablename, pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename))
FROM pg_tables
WHERE schemaname = 'ai';
```

### Issue: Rate Limiting Too Aggressive

**Symptoms:**
- Legitimate users getting 429 errors
- High rate of Retry-After responses

**Solutions:**
```bash
# 1. Increase rate limits
export RATE_LIMIT_USER=200
export RATE_LIMIT_PROJECT=100

# 2. Check current limits
curl https://your-domain.com/health/rate-limiter

# 3. Reset user's rate limit (admin only)
# Add endpoint in rate_limiter.py or use Redis CLI:
redis-cli -u $REDIS_URL DEL "rate_limit:user:USER_ID"

# 4. Monitor rate limit stats
# Add logging in rate_limiter.py

# 5. Adjust window size
# Increase from 60s to 120s in rate_limiter.py
```

---

## Security Hardening

### 1. Enable HTTPS Only

```bash
# Redirect all HTTP to HTTPS
# See Nginx configuration above

# Enforce HSTS
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
```

### 2. Database Security

```sql
-- Revoke public access
REVOKE ALL ON DATABASE openanalyst_prod FROM PUBLIC;

-- Use SSL connections
ALTER SYSTEM SET ssl = on;
SELECT pg_reload_conf();

-- Rotate credentials
ALTER USER openanalyst WITH PASSWORD 'new_secure_password';
```

### 3. Redis Security

```bash
# Require password
requirepass your_secure_redis_password

# Disable dangerous commands
rename-command FLUSHDB ""
rename-command FLUSHALL ""
rename-command CONFIG ""

# Bind to localhost only (if app is on same host)
bind 127.0.0.1
```

### 4. Application Security

```python
# Add rate limiting to all endpoints
# Add CORS restrictions
# Validate all inputs
# Use parameterized queries (already done with SQLAlchemy)
# Enable request logging
# Implement API key rotation
```

### 5. Firewall Rules

```bash
# Allow only necessary ports
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp    # SSH
sudo ufw allow 80/tcp    # HTTP
sudo ufw allow 443/tcp   # HTTPS
sudo ufw enable

# Restrict database access
sudo ufw allow from APP_SERVER_IP to any port 5432

# Restrict Redis access
sudo ufw allow from APP_SERVER_IP to any port 6379
```

---

## Backup and Recovery

### Database Backups

#### Automated Backups

```bash
#!/bin/bash
# /opt/openanalyst/backup.sh

BACKUP_DIR="/backups/openanalyst"
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="$BACKUP_DIR/openanalyst_$DATE.sql"

# Create backup
pg_dump "$DATABASE_URL" > "$BACKUP_FILE"

# Compress
gzip "$BACKUP_FILE"

# Delete backups older than 30 days
find "$BACKUP_DIR" -name "*.gz" -mtime +30 -delete

echo "Backup completed: ${BACKUP_FILE}.gz"
```

#### Cron Job

```bash
# Add to crontab
0 2 * * * /opt/openanalyst/backup.sh >> /var/log/openanalyst-backup.log 2>&1
```

#### Restore from Backup

```bash
# Decompress
gunzip openanalyst_20260127.sql.gz

# Restore
psql "$DATABASE_URL" < openanalyst_20260127.sql
```

### Redis Persistence

```bash
# Enable RDB snapshots in redis.conf
save 900 1
save 300 10
save 60 10000

# Manual snapshot
redis-cli BGSAVE

# Restore: Copy dump.rdb to Redis data directory and restart
```

---

## Performance Optimization

### 1. Database Connection Pooling

Already configured in `database/connection.py`:
```python
pool_size=10,
max_overflow=20,
pool_pre_ping=True
```

For high traffic, increase:
```python
pool_size=20,
max_overflow=40
```

### 2. Uvicorn Workers

```bash
# Development: 1 worker
uvicorn main:app --workers 1

# Production: (2 × CPU cores) + 1
# For 4 cores:
uvicorn main:app --workers 9
```

### 3. Redis Connection Pooling

Already configured in `middleware/rate_limiter.py` and `middleware/auth.py`

### 4. Enable Response Compression

Add to `main.py`:
```python
from fastapi.middleware.gzip import GZipMiddleware

app.add_middleware(GZipMiddleware, minimum_size=1000)
```

### 5. Database Query Optimization

```sql
-- Add covering indexes
CREATE INDEX idx_projects_owner_active ON ai.projects(owner_user_id, last_active_at);

-- Analyze query performance
EXPLAIN (ANALYZE, BUFFERS) SELECT * FROM ai.projects WHERE owner_user_id = 'user';
```

---

## Scaling Strategies

### Horizontal Scaling

1. **Load Balancer**: Nginx, HAProxy, or cloud load balancer
2. **Multiple App Instances**: Run 3+ instances behind load balancer
3. **Shared Redis**: All instances share same Redis
4. **Shared PostgreSQL**: All instances connect to same database

### Vertical Scaling

1. **Increase CPU**: More cores for more Uvicorn workers
2. **Increase RAM**: Larger caches, more connections
3. **Faster Storage**: SSD for database

### Database Scaling

1. **Read Replicas**: For read-heavy workloads
2. **Connection Pooling**: PgBouncer for many connections
3. **Sharding**: Split by project_id for massive scale

---

## Support and Maintenance

### Log Rotation

```bash
# /etc/logrotate.d/openanalyst
/var/log/openanalyst/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 0640 openanalyst openanalyst
    sharedscripts
    postrotate
        systemctl reload openanalyst
    endscript
}
```

### System Updates

```bash
# Update system packages
sudo apt-get update && sudo apt-get upgrade -y

# Update Python dependencies
pip install -r requirements.txt --upgrade

# Restart service
sudo systemctl restart openanalyst
```

### Database Maintenance

```sql
-- Weekly vacuum
VACUUM ANALYZE;

-- Monthly reindex
REINDEX DATABASE openanalyst_prod;

-- Check for bloat
SELECT schemaname, tablename,
       pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
FROM pg_tables
WHERE schemaname = 'ai'
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;
```

---

## Additional Resources

- **FastAPI Documentation**: https://fastapi.tiangolo.com/
- **PostgreSQL RLS**: https://www.postgresql.org/docs/current/ddl-rowsecurity.html
- **Redis Best Practices**: https://redis.io/docs/manual/patterns/
- **OAuth 2.0**: https://oauth.net/2/

---

## Getting Help

For issues not covered in this guide:

1. Check application logs for detailed error messages
2. Review health check endpoints for component status
3. Consult troubleshooting section above
4. Contact support with:
   - Error messages from logs
   - Health check output
   - Environment configuration (redact secrets)
   - Steps to reproduce the issue

---

**Last Updated:** 2026-01-27
**Version:** 3.0.0 (Phase 3 - Production Ready)
