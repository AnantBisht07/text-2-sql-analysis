###############################################################################
# Script 3B: Import AI Schema to Doltgres (PowerShell Version)
# This imports your REAL working data into Doltgres
###############################################################################

Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "Step 3: Importing AI Schema to Doltgres" -ForegroundColor Cyan
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""

# Check if Doltgres container is running
$running = docker ps --filter "name=doltgres-test" --format "{{.Names}}"
if ($running -ne "doltgres-test") {
    Write-Host "❌ Doltgres container not running" -ForegroundColor Red
    Write-Host "Start it with: .\scripts\migration\1_test_doltgres.ps1" -ForegroundColor Yellow
    exit 1
}

Write-Host "✅ Doltgres container found" -ForegroundColor Green

# Check if export file exists
if (-not (Test-Path "dumps/ai_schema.sql")) {
    Write-Host "❌ Export file not found: dumps/ai_schema.sql" -ForegroundColor Red
    Write-Host "Run .\scripts\migration\2_export_postgres_ai_schema.ps1 first" -ForegroundColor Yellow
    exit 1
}

Write-Host "✅ Export file found" -ForegroundColor Green

# Copy dump file into Doltgres container
Write-Host "Copying dump file to Doltgres container..." -ForegroundColor Yellow
docker cp dumps/ai_schema.sql doltgres-test:/tmp/

# Import AI schema
Write-Host "Importing AI schema..." -ForegroundColor Yellow
docker exec -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres -f /tmp/ai_schema.sql 2>&1 | Select-String -Pattern "ERROR" -Context 0,2

Write-Host "✅ AI schema import completed (check for errors above)" -ForegroundColor Green

# Verify data
Write-Host ""
Write-Host "Verifying imported tables..." -ForegroundColor Yellow
docker exec -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres -c @"
SELECT tablename
FROM pg_tables
WHERE schemaname = 'ai'
ORDER BY tablename;
"@

# Show row counts
Write-Host ""
Write-Host "Row counts in Doltgres:" -ForegroundColor Yellow
docker exec -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres -c @"
SELECT
    schemaname || '.' || relname as table_name,
    n_live_tup as row_count
FROM pg_stat_user_tables
WHERE schemaname = 'ai'
ORDER BY relname;
"@

# Commit the imported data
Write-Host ""
Write-Host "Creating Doltgres commit for AI schema..." -ForegroundColor Yellow

# Add all AI schema tables
docker exec -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres -c "SELECT DOLT_ADD('-A');" | Out-Null

# Commit
docker exec -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres -c "SELECT DOLT_COMMIT('-m', 'Initial import - AI schema with knowledge bases and session data');"

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Commit created" -ForegroundColor Green
} else {
    Write-Host "⚠️  Commit may have failed" -ForegroundColor Yellow
}

# Show commit history
Write-Host ""
Write-Host "Commit history:" -ForegroundColor Yellow
docker exec -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres -c "SELECT commit_hash, message, date FROM dolt_log LIMIT 5;"

Write-Host ""
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "✅ Import complete!" -ForegroundColor Green
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Your REAL working data is now in Doltgres!" -ForegroundColor Green
Write-Host ""
Write-Host "Test it:" -ForegroundColor Yellow
Write-Host "  docker exec -it -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres" -ForegroundColor Cyan
Write-Host "  SELECT * FROM ai.sql_agent_knowledge LIMIT 5;" -ForegroundColor Cyan
Write-Host ""
Write-Host "View version history:" -ForegroundColor Yellow
Write-Host "  SELECT * FROM dolt_log;" -ForegroundColor Cyan
