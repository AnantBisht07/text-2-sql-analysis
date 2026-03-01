-- =========================================
-- Doltgres Data Verification Script
-- Run this to verify data integrity
-- =========================================

-- Connect to Doltgres first:
-- psql -h localhost -p 5433 -U dolt -d postgres -f scripts/migration/4_verify_data.sql

\echo '========================================='
\echo 'Verifying Analytics Schema Migration'
\echo '========================================='
\echo ''

-- 1. Check all tables exist
\echo 'Step 1: Checking tables...'
SELECT
    schemaname,
    tablename
FROM pg_tables
WHERE schemaname = 'analytics'
ORDER BY tablename;

-- 2. Check row counts
\echo ''
\echo 'Step 2: Checking row counts...'
SELECT 'daily_usage' as table_name, COUNT(*) as rows FROM analytics.daily_usage
UNION ALL
SELECT 'api_keys', COUNT(*) FROM analytics.api_keys
UNION ALL
SELECT 'top_users', COUNT(*) FROM analytics.top_users
UNION ALL
SELECT 'user_breakdown', COUNT(*) FROM analytics.user_breakdown
UNION ALL
SELECT 'weekly_aggregates', COUNT(*) FROM analytics.weekly_aggregates;

-- 3. Sample data from each table
\echo ''
\echo 'Step 3: Sample data from daily_usage...'
SELECT * FROM analytics.daily_usage ORDER BY date DESC LIMIT 5;

\echo ''
\echo 'Step 4: Sample data from api_keys...'
SELECT * FROM analytics.api_keys LIMIT 5;

\echo ''
\echo 'Step 5: Sample data from top_users...'
SELECT * FROM analytics.top_users ORDER BY total_requests DESC LIMIT 5;

-- 4. Test version control features
\echo ''
\echo 'Step 6: Testing version control features...'

-- Check commit history
\echo 'Commit history:'
SELECT
    commit_hash,
    committer,
    message,
    date
FROM dolt_log
ORDER BY date DESC
LIMIT 5;

-- Check branches
\echo ''
\echo 'Available branches:'
SELECT * FROM dolt_branches;

-- 5. Test time-travel query
\echo ''
\echo 'Step 7: Testing time-travel query...'

-- Insert test data
INSERT INTO analytics.daily_usage (date, total_requests, total_credits)
VALUES (CURRENT_DATE, 999, 999.99);

-- Commit the change
SELECT DOLT_ADD('analytics.daily_usage');
SELECT DOLT_COMMIT('-m', 'Test insert for verification');

-- Query current state
\echo 'Current data (should include test row):'
SELECT * FROM analytics.daily_usage WHERE total_requests = 999;

-- Query previous state (time-travel!)
\echo ''
\echo 'Previous state (should NOT include test row):'
SELECT * FROM analytics.daily_usage AS OF 'HEAD~1' WHERE total_requests = 999;

-- Clean up test data
DELETE FROM analytics.daily_usage WHERE total_requests = 999;
SELECT DOLT_ADD('analytics.daily_usage');
SELECT DOLT_COMMIT('-m', 'Cleanup test data');

\echo ''
\echo '========================================='
\echo 'Verification Summary'
\echo '========================================='
\echo ''
\echo 'If all queries above returned data:'
\echo '  ✅ Migration successful!'
\echo '  ✅ Version control working!'
\echo '  ✅ Time-travel queries working!'
\echo ''
\echo 'Next steps:'
\echo '  1. Compare row counts with PostgreSQL'
\echo '  2. Test SQL Agent with Doltgres'
\echo '  3. If everything works, switch to production'
\echo ''
