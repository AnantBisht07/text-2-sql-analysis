# 🪟 Windows Deployment - Rebuild with Doltgres

## 🚀 Quick Rebuild (3 Commands)

```powershell
# 1. Stop and remove old containers
docker-compose down -v

# 2. Rebuild with no cache
docker-compose build --no-cache

# 3. Start services
docker-compose up -d
```

---

## 📋 **Step-by-Step Deployment**

### **Step 1: Navigate to Project Directory**
```powershell
cd C:\Users\p\Downloads\text-2-sql_openanalyst-main\text-2-sql_openanalyst-main
```

### **Step 2: Stop Old Containers**
```powershell
# Stop all services and remove volumes
docker-compose down -v

# Remove old PostgreSQL containers (if any)
docker rm -f pgvector-1 2>$null
docker rm -f doltgres-test 2>$null
```

### **Step 3: Clean Up Old Volumes (Optional)**
```powershell
# WARNING: This deletes ALL database data!
# Only run if you want a fresh start

docker volume rm text-2-sql_openanalyst-main_pgvector_data 2>$null
docker volume rm text-2-sql_openanalyst-main_doltgres_data 2>$null
```

### **Step 4: Pull Doltgres Image**
```powershell
docker pull dolthub/doltgres-server:latest
```

### **Step 5: Build Application Images**
```powershell
# Build with no cache (ensures all changes applied)
docker-compose build --no-cache

# Or build specific service
# docker-compose build --no-cache agent-os-1
```

### **Step 6: Start Services**
```powershell
docker-compose up -d
```

### **Step 7: Verify Services**
```powershell
# Check running containers
docker-compose ps

# Should show:
# - doltgres (healthy)
# - redis-1 (healthy)
# - agent-os-1 (running)
# - text2sql-app (running)
```

### **Step 8: View Logs**
```powershell
# All logs
docker-compose logs -f

# Specific service
docker-compose logs -f agent-os-1

# Doltgres logs
docker-compose logs -f doltgres
```

---

## ✅ **Verify Doltgres is Running**

```powershell
# Check Doltgres connection
docker-compose exec doltgres pg_isready -U postgres

# Should output: /var/run/postgresql:5432 - accepting connections
```

```powershell
# Connect to Doltgres
docker-compose exec doltgres psql -U postgres

# Inside psql:
\l          # List databases
\dt         # List tables
\q          # Quit
```

---

## 🧪 **Test the Setup**

### **Test 1: Check Services Health**
```powershell
# Doltgres health
docker-compose exec doltgres pg_isready -U postgres

# Redis health
docker-compose exec redis-1 redis-cli ping
# Should output: PONG
```

### **Test 2: Test API Endpoint**
```powershell
# Using curl (if installed)
curl http://localhost:8000/health

# Using PowerShell
Invoke-WebRequest -Uri http://localhost:8000/health
```

### **Test 3: Check Doltgres from Host**
```powershell
# Install psql on Windows if needed:
# winget install PostgreSQL.PostgreSQL

# Connect from host machine
psql -h localhost -p 5433 -U postgres -d postgres
# Password: password
```

---

## 📊 **Database Verification**

```powershell
# Connect to Doltgres
docker-compose exec doltgres psql -U postgres

# Create a test table
CREATE TABLE test_ga (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100)
);

# Insert test data
INSERT INTO test_ga (name) VALUES ('Test Data');

# Query
SELECT * FROM test_ga;

# Doltgres version control!
# Exit psql first (\q), then:
```

```powershell
# Check Doltgres version control features
docker-compose exec doltgres dolt status
docker-compose exec doltgres dolt log
```

---

## 🔍 **Troubleshooting**

### **Issue: Port Already in Use**
```powershell
# Check what's using port 5433
netstat -ano | findstr :5433

# Kill process (replace PID)
taskkill /PID <PID> /F

# Or change port in .env file
# DB_PORT=5434
```

### **Issue: Container Won't Start**
```powershell
# Check logs
docker-compose logs doltgres

# Check container status
docker-compose ps

# Restart specific service
docker-compose restart doltgres
```

### **Issue: Build Fails**
```powershell
# Clean Docker cache
docker system prune -a

# Rebuild from scratch
docker-compose down -v
docker-compose build --no-cache --pull
docker-compose up -d
```

### **Issue: Can't Connect to Doltgres**
```powershell
# Check if Doltgres is listening
docker-compose exec doltgres netstat -tlnp | findstr 5432

# Check environment variables
docker-compose exec doltgres env | findstr POSTGRES

# Restart Doltgres
docker-compose restart doltgres
```

---

## 📝 **After Deployment**

### **1. Test with Postman**
See `POSTMAN_TESTING.md` for complete testing guide.

### **2. Check Data Storage**
```powershell
# Find Docker volume location
docker volume inspect text-2-sql_openanalyst-main_doltgres_data

# Look for "Mountpoint" in the output
```

### **3. Backup Doltgres Data (Optional)**
```powershell
# Export database
docker-compose exec -T doltgres pg_dump -U postgres postgres > backup.sql

# Restore later
docker-compose exec -T doltgres psql -U postgres postgres < backup.sql
```

---

## 🎯 **Next Steps**

1. ✅ Verify all services are running: `docker-compose ps`
2. ✅ Test Doltgres connection: `docker-compose exec doltgres psql -U postgres`
3. ✅ Test GA integration with Postman (see `POSTMAN_TESTING.md`)
4. ✅ Monitor logs: `docker-compose logs -f agent-os-1`

---

## 📊 **Service Endpoints**

After deployment, these services are available:

| Service | URL | Purpose |
|---------|-----|---------|
| Doltgres | `localhost:5433` | Version-controlled database |
| Redis | `localhost:6380` | Cache |
| AgentOS API | `http://localhost:8000` | Main API |
| Text2SQL API | `http://localhost:8001` | Text2SQL API |

---

## 🔄 **Useful Commands**

```powershell
# View all containers
docker-compose ps

# Stop all services
docker-compose stop

# Start all services
docker-compose start

# Restart specific service
docker-compose restart agent-os-1

# View logs
docker-compose logs -f agent-os-1

# Execute command in container
docker-compose exec agent-os-1 bash

# Remove everything (including volumes)
docker-compose down -v
```

---

**Ready to rebuild!** 🚀

Just run these three commands:
```powershell
docker-compose down -v
docker-compose build --no-cache
docker-compose up -d
```
