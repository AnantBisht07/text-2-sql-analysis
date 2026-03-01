# 🚀 Doltgres Migration - Step by Step

This folder contains everything you need to migrate from PostgreSQL to Doltgres.

---

## 📋 What You'll Do

1. **Test Doltgres** - Set up test container, verify it works
2. **Export Data** - Backup your PostgreSQL analytics data
3. **Import to Doltgres** - Load data into Doltgres test container
4. **Verify** - Make sure everything works correctly
5. **Switch** - Replace PostgreSQL with Doltgres in production

---

## ⚡ Quick Start

### Prerequisites
- ✅ Docker running
- ✅ Current system working (PostgreSQL + SQL Agent)
- ✅ 30 minutes of time

### Step-by-Step Commands

```bash
# Navigate to project root
cd c:\Users\p\Downloads\text-2-sql_openanalyst-main\text-2-sql_openanalyst-main

# Step 1: Test Doltgres (5 minutes)
bash scripts/migration/1_test_doltgres.sh

# Step 2: Export PostgreSQL data (2 minutes)
bash scripts/migration/2_export_postgres.sh

# Step 3: Import to Doltgres (5 minutes)
bash scripts/migration/3_import_to_doltgres.sh

# Step 4: Verify data integrity (3 minutes)
psql -h localhost -p 5433 -U dolt -d postgres -f scripts/migration/4_verify_data.sql

# Step 5: Switch to production (10 minutes)
# ⚠️ Only do this after verifying everything works!
bash scripts/migration/5_switch_to_doltgres.sh
```

---

## 🎯 Expected Results

### After Step 1 (Test Doltgres)
You should see:
```
✅ Doltgres image pulled successfully
✅ Doltgres container is running
✅ Successfully connected to Doltgres
✅ Version control features working

Doltgres is running on: localhost:5433
```

### After Step 2 (Export)
You should see:
```
✅ Analytics schema exported successfully
✅ Knowledge base exported successfully

Exported files:
  - dumps/analytics_schema.sql
  - dumps/analytics_knowledge.sql
```

### After Step 3 (Import)
You should see:
```
✅ Analytics schema imported successfully
✅ Knowledge base imported successfully
✅ Initial commit created

Row counts in Doltgres:
daily_usage    | 32
api_keys       | 9
top_users      | 5
user_breakdown | 4
```

### After Step 4 (Verify)
All queries should return data, ending with:
```
✅ Migration successful!
✅ Version control working!
✅ Time-travel queries working!
```

### After Step 5 (Switch to Production)
You should see:
```
✅ Migration Complete!

Services:
  - Doltgres Database: localhost:5432
  - Text2SQL API: http://localhost:8001
  - AgentOS: http://localhost:8000
```

---

## 🔍 Testing Checklist

Before switching to production, verify:

- [ ] All tables imported (daily_usage, api_keys, top_users, user_breakdown)
- [ ] Row counts match PostgreSQL
- [ ] Sample queries return correct data
- [ ] Version control works (dolt_log shows commits)
- [ ] Time-travel queries work (AS OF works)
- [ ] SQL Agent can query Doltgres
- [ ] No error messages in verification script

---

## 🆘 Troubleshooting

### Error: "Doltgres container failed to start"
```bash
# Check logs
docker logs doltgres-test

# Common fix: Port already in use
docker stop doltgres-test
docker rm doltgres-test
bash scripts/migration/1_test_doltgres.sh
```

### Error: "Export file not found"
```bash
# Make sure PostgreSQL is running
docker-compose ps

# Re-run export
bash scripts/migration/2_export_postgres.sh
```

### Error: "Row counts don't match"
```bash
# Compare PostgreSQL vs Doltgres
docker exec text-2-sql_openanalyst-main-db-1 psql -U postgres -d postgres -c "SELECT COUNT(*) FROM analytics.daily_usage;"
docker exec doltgres-test psql -U dolt -d postgres -c "SELECT COUNT(*) FROM analytics.daily_usage;"

# If different, re-import
bash scripts/migration/3_import_to_doltgres.sh
```

### Need to Rollback?
```bash
# If you switched to production but want to go back:
docker-compose down
cp docker-compose.yml.postgresql.backup docker-compose.yml
docker-compose up -d
```

---

## 📚 Useful Commands

### Connect to Doltgres Test
```bash
psql -h localhost -p 5433 -U dolt -d postgres
# Password: password
```

### Connect to Doltgres Production (after switch)
```bash
docker exec -it doltgres-production psql -U postgres -d postgres
```

### View Commit History
```sql
SELECT * FROM dolt_log;
```

### Time-Travel Query
```sql
-- See data as it was 2 commits ago
SELECT * FROM analytics.daily_usage AS OF 'HEAD~2';
```

### Create Manual Commit
```sql
SELECT DOLT_ADD('analytics.daily_usage');
SELECT DOLT_COMMIT('-m', 'Manual data update');
```

### View Branches
```sql
SELECT * FROM dolt_branches;
```

---

## ✅ Success Criteria

You're ready to switch to production when:

1. ✅ All verification checks pass
2. ✅ Row counts match between PostgreSQL and Doltgres
3. ✅ SQL Agent works with Doltgres (test on port 5433)
4. ✅ Version control features work
5. ✅ No error messages
6. ✅ You have a backup of PostgreSQL data

---

## 📞 Need Help?

If you get stuck:
1. Check error messages carefully
2. Review troubleshooting section above
3. Check Doltgres docs: https://docs.doltgres.com
4. File issue on GitHub: https://github.com/dolthub/doltgresql/issues

---

## Next Steps After Migration

Once running on Doltgres:
1. Set up automated daily commits
2. Explore branching for dev/staging/prod
3. Configure DoltHub remote for cloud backups
4. Add virtual table versioning (later phase)
