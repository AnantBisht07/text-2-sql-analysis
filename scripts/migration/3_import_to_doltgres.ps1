###############################################################################
# Script 3: Import Data to Doltgres (PowerShell Version)
# This script imports your PostgreSQL data into Doltgres with version control
###############################################################################

Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "Step 3: Importing Data to Doltgres" -ForegroundColor Cyan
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

# Check if export files exist
if (-not (Test-Path "dumps/olist_ecommerce.sql")) {
    Write-Host "❌ Export file not found: dumps/olist_ecommerce.sql" -ForegroundColor Red
    Write-Host "Run .\scripts\migration\2_export_postgres.ps1 first" -ForegroundColor Yellow
    exit 1
}

Write-Host "✅ Export files found" -ForegroundColor Green

# Copy dump files into Doltgres container
Write-Host "Copying dump files to Doltgres container..." -ForegroundColor Yellow
docker cp dumps/olist_ecommerce.sql doltgres-test:/tmp/

if (Test-Path "dumps/public_schema.sql") {
    docker cp dumps/public_schema.sql doltgres-test:/tmp/
}

# Import olist_ecommerce schema
Write-Host "Importing olist_ecommerce schema..." -ForegroundColor Yellow
docker exec -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres -f /tmp/olist_ecommerce.sql

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ olist_ecommerce schema imported successfully" -ForegroundColor Green
} else {
    Write-Host "⚠️  Some errors during import (this may be okay)" -ForegroundColor Yellow
}

# Import public schema if it exists
if (Test-Path "dumps/public_schema.sql") {
    Write-Host "Importing public schema..." -ForegroundColor Yellow
    docker exec -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres -f /tmp/public_schema.sql

    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ public schema imported successfully" -ForegroundColor Green
    } else {
        Write-Host "⚠️  public schema import had errors" -ForegroundColor Yellow
    }
}

# Verify data
Write-Host ""
Write-Host "Verifying imported data..." -ForegroundColor Yellow
docker exec -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres -c @"
SELECT
    schemaname,
    tablename
FROM pg_tables
WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
ORDER BY schemaname, tablename;
"@

# Show row counts
Write-Host ""
Write-Host "Row counts in Doltgres:" -ForegroundColor Yellow
docker exec -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres -c @"
SELECT 
    schemaname || '.' || relname as table_name,
    n_live_tup as row_count
FROM pg_stat_user_tables
ORDER BY schemaname, relname;
"@

# Commit the imported data
Write-Host ""
Write-Host "Creating initial Doltgres commit..." -ForegroundColor Yellow

# First, add all tables
docker exec -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres -c "SELECT DOLT_ADD('-A');"

# Then commit
docker exec -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres -c "SELECT DOLT_COMMIT('-m', 'Initial import from PostgreSQL - olist_ecommerce data');"

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Initial commit created" -ForegroundColor Green
} else {
    Write-Host "⚠️  Failed to create commit (may already exist)" -ForegroundColor Yellow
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
Write-Host "Your data is now in Doltgres with version control!" -ForegroundColor Green
Write-Host ""
Write-Host "Test it:" -ForegroundColor Yellow
Write-Host "  docker exec -it doltgres-test psql -h 127.0.0.1 -U postgres -d postgres" -ForegroundColor Cyan
Write-Host "  \dt olist_ecommerce.*" -ForegroundColor Cyan
Write-Host ""
Write-Host "View version history:" -ForegroundColor Yellow
Write-Host "  SELECT * FROM dolt_log;" -ForegroundColor Cyan

