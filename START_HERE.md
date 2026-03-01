# 🎯 START HERE - Doltgres Migration

Welcome! This guide will help you migrate from PostgreSQL to Doltgres.

---

## 📖 What is This?

You're adding **version control** to your database. Just like Git tracks code changes, Doltgres will track **data changes**.

### Before (PostgreSQL):
```
You: "What was my daily usage on January 15?"
Database: "I don't know, I only have current data"
```

### After (Doltgres):
```
You: "What was my daily usage on January 15?"
Database: "Here it is, exactly as it was on that date"

You: "What changed between Jan 15 and Jan 20?"
Database: "Here are all the changes with who/when/why"
```

---

## 🗂️ New Files Created

All migration tools are ready in your project:

```
text-2-sql_openanalyst-main/
├── START_HERE.md  ← You are here
├── DOLTGRES_MIGRATION_GUIDE.md  ← Detailed documentation
├── scripts/migration/
│   ├── README.md  ← Step-by-step commands
│   ├── 1_test_doltgres.sh  ← Test Doltgres setup
│   ├── 2_export_postgres.sh  ← Export your data
│   ├── 3_import_to_doltgres.sh  ← Import to Doltgres
│   ├── 4_verify_data.sql  ← Verify everything works
│   └── 5_switch_to_doltgres.sh  ← Switch to production
├── docker-compose.doltgres.yml  ← Doltgres configuration
└── doltgres/  ← Data will be stored here
```

---

## ⚡ Quick Start (30 Minutes)

### Open Your Terminal

```bash
# 1. Navigate to project
cd c:\Users\p\Downloads\text-2-sql_openanalyst-main\text-2-sql_openanalyst-main

# 2. Run migration scripts in order
bash scripts/migration/1_test_doltgres.sh
bash scripts/migration/2_export_postgres.sh
bash scripts/migration/3_import_to_doltgres.sh

# 3. Verify everything works
psql -h localhost -p 5433 -U dolt -d postgres -f scripts/migration/4_verify_data.sql

# 4. If verification passes, switch to production
bash scripts/migration/5_switch_to_doltgres.sh
```

---

## 📋 What Each Script Does

### Script 1: Test Doltgres (5 min)
- Downloads Doltgres Docker image
- Starts test container on port 5433
- Tests version control features
- **You can test without affecting current system**

### Script 2: Export Data (2 min)
- Backs up your analytics schema from PostgreSQL
- Creates SQL dump files in `dumps/` folder
- **Your current system keeps running**

### Script 3: Import to Doltgres (5 min)
- Loads your data into Doltgres test container
- Creates initial commit (version control snapshot)
- **Still not touching production**

### Script 4: Verify Data (3 min)
- Compares data integrity
- Tests version control features
- Tests time-travel queries
- **Makes sure everything works before switching**

### Script 5: Switch to Production (10 min)
- **⚠️ This changes your production setup**
- Stops PostgreSQL
- Starts Doltgres on port 5432
- Restarts all services
- **Only run this after verification passes**

---

## 🎯 Decision Points

### When to Run This?

**Good Time:**
- ✅ You have 30-60 minutes free
- ✅ Not during critical operations
- ✅ You've read this guide
- ✅ You understand what version control is

**Bad Time:**
- ❌ In a rush
- ❌ During production demo
- ❌ Without backup

### What Can Go Wrong?

**Low Risk (Steps 1-4):**
- These test in parallel with your current system
- If something fails, just re-run the script
- Your production system is unaffected

**Medium Risk (Step 5):**
- Switches production to Doltgres
- Can rollback if needed
- Have backup ready

---

## 🔍 How to Know It's Working

### After Each Script

**Script 1:**
```
✅ Doltgres image pulled successfully
✅ Doltgres container is running
✅ Version control features working
```

**Script 2:**
```
✅ Analytics schema exported successfully
Exported files:
  - dumps/analytics_schema.sql (check this exists)
```

**Script 3:**
```
✅ Analytics schema imported successfully
✅ Initial commit created
Row counts: (should match your data)
  daily_usage: 32
  api_keys: 9
```

**Script 4:**
```
All queries return data
✅ Migration successful!
✅ Version control working!
✅ Time-travel queries working!
```

**Script 5:**
```
✅ Migration Complete!
Services running:
  - Doltgres Database: localhost:5432
  - Text2SQL API: http://localhost:8001
  - AgentOS: http://localhost:8000
```

---

## 🆘 What If Something Fails?

### Script 1 Failed
```bash
# Check Docker is running
docker ps

# Try pulling image manually
docker pull dolthub/doltgresql:latest

# Re-run script
bash scripts/migration/1_test_doltgres.sh
```

### Script 2 Failed
```bash
# Check PostgreSQL is running
docker-compose ps

# Start if needed
docker-compose up -d db

# Re-run export
bash scripts/migration/2_export_postgres.sh
```

### Script 3 Failed
```bash
# Check Doltgres test container is running
docker ps | grep doltgres-test

# View logs
docker logs doltgres-test

# Re-run import
bash scripts/migration/3_import_to_doltgres.sh
```

### Script 4 Shows Errors
```bash
# Compare data manually
# PostgreSQL:
docker exec text-2-sql_openanalyst-main-db-1 psql -U postgres -d postgres -c "SELECT COUNT(*) FROM analytics.daily_usage;"

# Doltgres:
docker exec doltgres-test psql -U dolt -d postgres -c "SELECT COUNT(*) FROM analytics.daily_usage;"

# If counts don't match, re-import
bash scripts/migration/3_import_to_doltgres.sh
```

### Script 5 Failed - Need to Rollback
```bash
# Stop everything
docker-compose down

# Restore PostgreSQL config
cp docker-compose.yml.postgresql.backup docker-compose.yml

# Start with PostgreSQL
docker-compose up -d

# You're back to where you started
```

---

## ✅ Checklist Before Starting

- [ ] I understand what version control for databases means
- [ ] I have 30-60 minutes available
- [ ] My current system is working (test it now)
- [ ] Docker is running
- [ ] I've read this guide

---

## 📚 Additional Resources

**Detailed Documentation:**
- `DOLTGRES_MIGRATION_GUIDE.md` - Complete technical guide
- `scripts/migration/README.md` - Command reference
- https://docs.doltgres.com - Official Doltgres docs

**Commands You'll Use After Migration:**
```sql
-- View commit history
SELECT * FROM dolt_log;

-- See data from the past
SELECT * FROM analytics.daily_usage AS OF '2026-01-15';

-- See what changed
SELECT * FROM dolt_diff('analytics.daily_usage', 'yesterday', 'today');

-- Create manual commit
SELECT DOLT_ADD('analytics.daily_usage');
SELECT DOLT_COMMIT('-m', 'Updated analytics data');
```

---

## 🚀 Ready to Begin?

1. **Read this entire page** ✓
2. **Open terminal**
3. **Run Script 1**
4. **Follow the output messages**
5. **Come back here if you get stuck**

---

## 💬 Questions?

**"What if I just want to test without changing production?"**
→ Run Scripts 1-4 only. These test in parallel.

**"Can I keep using PostgreSQL?"**
→ Yes! Doltgres is PostgreSQL-compatible. Same queries work.

**"What if Doltgres is too slow?"**
→ It's ~5x slower currently. For analytics, this is usually fine. Test and see.

**"Can I go back to PostgreSQL?"**
→ Yes! Use the rollback command in Script 5 section above.

**"Will my SQL Agent still work?"**
→ Yes! It connects the same way, just to Doltgres instead.

---

## 🎉 What You'll Gain

After migration, you'll have:

1. ✅ **Full version history** of all data changes
2. ✅ **Time-travel queries** to see data at any point
3. ✅ **Compliance-ready** audit trail
4. ✅ **Branching** capability (dev/staging/prod)
5. ✅ **Cloud backups** via DoltHub
6. ✅ **Diff capabilities** to see what changed

All while keeping the same SQL queries and agent functionality!

---

## 🏁 Start Now

Open your terminal and run:

```bash
cd c:\Users\p\Downloads\text-2-sql_openanalyst-main\text-2-sql_openanalyst-main
bash scripts/migration/1_test_doltgres.sh
```

Good luck! 🚀
