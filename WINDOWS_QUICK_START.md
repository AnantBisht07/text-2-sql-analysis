# 🚀 Windows Quick Start - Doltgres Migration

You're on Windows! Use these PowerShell commands instead of bash.

---

## ⚡ Quick Commands (Copy and Run)

Open **PowerShell** and run these commands **one by one**:

### Step 1: Test Doltgres (5 minutes)

```powershell
cd C:\Users\p\Downloads\text-2-sql_openanalyst-main\text-2-sql_openanalyst-main

.\scripts\migration\1_test_doltgres.ps1
```

**Expected Output:**
```
✅ Doltgres image pulled successfully
✅ Doltgres container is running
✅ Successfully connected to Doltgres
✅ Version control features working
✅ Doltgres test setup complete!
```

---

### Step 2: Export PostgreSQL Data (2 minutes)

```powershell
.\scripts\migration\2_export_postgres.ps1
```

**Expected Output:**
```
✅ PostgreSQL container found
✅ Analytics schema exported successfully
✅ Export complete!

Exported files:
  - dumps/analytics_schema.sql
```

---

### Step 3: Import to Doltgres (5 minutes)

```powershell
.\scripts\migration\3_import_to_doltgres.ps1
```

**Expected Output:**
```
✅ Doltgres container found
✅ Export files found
✅ Analytics schema imported successfully
✅ Initial commit created
✅ Import complete!
```

---

### Step 4: Verify Data (Manual Testing)

Connect to Doltgres and test manually:

```powershell
docker exec -it doltgres-test psql -U dolt -d postgres
```

**Password:** `password`

Then run these SQL commands inside Doltgres:

```sql
-- Check tables exist
SELECT schemaname, tablename
FROM pg_tables
WHERE schemaname = 'analytics'
ORDER BY tablename;

-- Check row counts
SELECT 'daily_usage' as table_name, COUNT(*) FROM analytics.daily_usage
UNION ALL
SELECT 'api_keys', COUNT(*) FROM analytics.api_keys
UNION ALL
SELECT 'top_users', COUNT(*) FROM analytics.top_users;

-- Test version control - View commits
SELECT * FROM dolt_log;

-- Test time-travel - Insert test data
INSERT INTO analytics.daily_usage (date, total_requests, total_credits)
VALUES (CURRENT_DATE, 999, 999.99);

-- Commit the change
SELECT DOLT_ADD('analytics.daily_usage');
SELECT DOLT_COMMIT('-m', 'Test commit');

-- Query current state (should include test row)
SELECT * FROM analytics.daily_usage WHERE total_requests = 999;

-- Time-travel query - see previous state (should NOT include test row)
SELECT * FROM analytics.daily_usage AS OF 'HEAD~1' WHERE total_requests = 999;

-- Clean up
DELETE FROM analytics.daily_usage WHERE total_requests = 999;
SELECT DOLT_ADD('analytics.daily_usage');
SELECT DOLT_COMMIT('-m', 'Cleanup test');

-- Exit
\q
```

**If all queries work:** ✅ Migration successful! Version control working!

---

## 📋 Troubleshooting

### Error: "Cannot run script - execution policy"

```powershell
# Run this first to allow scripts
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### Error: "Docker command not found"

Make sure Docker Desktop is running:
1. Open Docker Desktop
2. Wait for it to start
3. Try the command again

### Error: "PostgreSQL container not running"

```powershell
# Start your current system
docker-compose up -d

# Wait a few seconds, then try again
.\scripts\migration\2_export_postgres.ps1
```

### Error: "Doltgres container not running"

```powershell
# Re-run step 1
.\scripts\migration\1_test_doltgres.ps1
```

---

## ✅ After Verification Passes

Once all tests pass, you can switch to production.

**For now, STOP HERE** and let the test container run. Test your SQL Agent with it:

```powershell
# Connect to Doltgres test (port 5433) instead of PostgreSQL (port 5432)
# Update DB_PORT temporarily in your .env file:
# DB_PORT=5433

# Test SQL Agent queries work
# Then switch back to 5432
```

---

## 🎯 What You Have Now

After running steps 1-3:

- ✅ Doltgres test container running on `localhost:5433`
- ✅ Your analytics data copied to Doltgres
- ✅ Version control enabled (commits, time-travel queries)
- ✅ PostgreSQL still running on `localhost:5432` (production untouched)

---

## 🔄 Next Steps (Later)

Once you're comfortable:

1. Update `docker-compose.yml` to use Doltgres
2. Switch production from PostgreSQL to Doltgres
3. Start using version control in your daily workflow

For now, enjoy testing! 🎉

---

## 🚀 Useful Commands

### View running containers
```powershell
docker ps
```

### View Doltgres logs
```powershell
docker logs doltgres-test
```

### Connect to Doltgres
```powershell
docker exec -it doltgres-test psql -U dolt -d postgres
```

### Stop test container (when done testing)
```powershell
docker stop doltgres-test
docker rm doltgres-test
```

### Restart test container
```powershell
docker start doltgres-test
```

---

## 📚 Resources

- Full guide: [START_HERE.md](START_HERE.md)
- Doltgres docs: https://docs.doltgres.com
- Your migration scripts: `scripts/migration/`

---

**Ready? Run the first command!** 🚀

```powershell
.\scripts\migration\1_test_doltgres.ps1
```
