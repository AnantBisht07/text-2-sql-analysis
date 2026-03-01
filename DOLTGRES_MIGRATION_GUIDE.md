# 🚀 Doltgres Migration Guide

This guide walks you through migrating from PostgreSQL to Doltgres for version-controlled analytics.

---

## 📋 Prerequisites Checklist

Before starting, ensure you have:
- ✅ Docker and Docker Compose installed
- ✅ Current PostgreSQL database running with analytics data
- ✅ Backup of current database (safety first!)
- ✅ At least 5GB free disk space

---

## 🎯 Migration Overview

We'll follow these phases:

1. **Phase 1: Research & Testing** (Days 1-3)
   - Set up Doltgres container alongside PostgreSQL
   - Test compatibility
   - Verify pgvector works (if needed)

2. **Phase 2: Parallel Deployment** (Days 4-7)
   - Run both PostgreSQL and Doltgres
   - Sync data between them
   - Test SQL Agent with both databases

3. **Phase 3: Full Migration** (Week 2)
   - Switch to Doltgres as primary
   - Remove PostgreSQL
   - Enable version control features

---

## PHASE 1: RESEARCH & TESTING

### Step 1: Pull Doltgres Docker Image

```bash
# Pull the official Doltgres image
docker pull dolthub/doltgresql:latest

# Verify it downloaded
docker images | grep doltgresql
```

### Step 2: Create Test Doltgres Container

We'll run Doltgres on a different port (5433) while PostgreSQL stays on 5432.

```bash
# Run Doltgres test container
docker run -d \
  --name doltgres-test \
  -p 5433:5432 \
  -e DOLT_PASSWORD=password \
  -v doltgres-test-data:/var/lib/doltgres \
  dolthub/doltgresql:latest
```

### Step 3: Connect to Doltgres

```bash
# Connect using psql
psql -h localhost -p 5433 -U dolt -d postgres

# Default credentials:
# Username: dolt
# Password: password
# Database: postgres
```

### Step 4: Test Basic Operations

```sql
-- Inside Doltgres:

-- Create a test table
CREATE TABLE test_version_control (
    id SERIAL PRIMARY KEY,
    data TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Insert data
INSERT INTO test_version_control (data) VALUES ('First entry');

-- Stage and commit (Git-style!)
SELECT DOLT_ADD('test_version_control');
SELECT DOLT_COMMIT('-m', 'Initial commit');

-- View commit history
SELECT * FROM dolt_log;

-- Insert more data
INSERT INTO test_version_control (data) VALUES ('Second entry');

-- Commit again
SELECT DOLT_ADD('test_version_control');
SELECT DOLT_COMMIT('-m', 'Added second entry');

-- Time-travel query!
SELECT * FROM test_version_control AS OF 'HEAD~1';
-- Should show only first entry

SELECT * FROM test_version_control;
-- Should show both entries

-- Success! Version control is working! ✅
```

---

## PHASE 2: PARALLEL DEPLOYMENT

### Step 5: Export PostgreSQL Analytics Data

Run this script to export your analytics schema:

```bash
# Execute the export script
./scripts/migration/2_export_postgres.sh
```

This creates: `dumps/analytics_schema.sql`

### Step 6: Import to Doltgres

```bash
# Execute the import script
./scripts/migration/3_import_to_doltgres.sh
```

### Step 7: Verify Data Integrity

```bash
# Connect to both databases and compare
psql -h localhost -p 5432 -U postgres -d postgres -c "SELECT COUNT(*) FROM analytics.daily_usage;"
psql -h localhost -p 5433 -U dolt -d postgres -c "SELECT COUNT(*) FROM analytics.daily_usage;"

# Counts should match!
```

---

## PHASE 3: FULL MIGRATION

### Step 8: Update docker-compose.yml

Replace PostgreSQL service with Doltgres (we'll create this file next).

### Step 9: Update Connection Strings

Change `DB_PORT` from 5432 to 5433 temporarily, then back to 5432 after migration.

### Step 10: Enable Version Control in Your Workflow

Start using Dolt commands in your SQL queries:

```sql
-- After loading daily data
SELECT DOLT_ADD('analytics.daily_usage');
SELECT DOLT_COMMIT('-m', 'Daily analytics update - 2026-02-02');

-- Query historical data
SELECT * FROM analytics.daily_usage AS OF '2026-01-15';

-- See what changed
SELECT * FROM dolt_diff('analytics.daily_usage', 'yesterday_commit', 'today_commit');
```

---

## 🎉 Success Criteria

You'll know migration is complete when:
- ✅ All analytics queries return correct results
- ✅ SQL Agent works with Doltgres
- ✅ You can commit and view history
- ✅ Time-travel queries work
- ✅ Performance is acceptable (5x slower than PostgreSQL is expected)

---

## 🆘 Troubleshooting

### Issue: "Connection refused on port 5433"
**Solution:** Check Doltgres container is running: `docker ps | grep doltgres`

### Issue: "pgvector extension not found"
**Solution:** Wait for extension support to mature, or file issue on Doltgres GitHub

### Issue: "Query is too slow"
**Solution:** This is expected in beta. Index your tables and monitor performance.

---

## 📚 Useful Commands

```bash
# View Doltgres logs
docker logs doltgres-test

# Connect to Doltgres
psql -h localhost -p 5433 -U dolt -d postgres

# Backup Doltgres data
docker exec doltgres-test doltgresql backup

# Restart Doltgres
docker restart doltgres-test
```

---

## Next Steps

After successful migration, explore:
- Setting up DoltHub remote for cloud backups
- Branching strategies (dev/staging/prod)
- Automated daily commits via cron
- Time-travel analytics dashboards
