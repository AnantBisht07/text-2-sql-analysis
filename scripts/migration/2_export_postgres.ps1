###############################################################################
# Script 2: Export PostgreSQL Data (PowerShell Version)
# This script exports your existing data from PostgreSQL for Doltgres migration
###############################################################################

Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "Step 2: Exporting PostgreSQL Data" -ForegroundColor Cyan
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""

# Create dumps directory
New-Item -ItemType Directory -Force -Path dumps | Out-Null

# Get container name
$PG_CONTAINER = "text-2-sql_openanalyst-main-pgvector-1"

# Check if PostgreSQL container is running
$running = docker ps --filter "name=$PG_CONTAINER" --format "{{.Names}}"
if ($running -ne $PG_CONTAINER) {
    Write-Host "❌ PostgreSQL container not running" -ForegroundColor Red
    Write-Host "Start it with: docker-compose up -d pgvector" -ForegroundColor Yellow
    exit 1
}

Write-Host "✅ PostgreSQL container found" -ForegroundColor Green

# List available schemas
Write-Host ""
Write-Host "Available schemas in database:" -ForegroundColor Yellow
docker exec $PG_CONTAINER psql -U ai -d ai -t -c "SELECT schema_name FROM information_schema.schemata WHERE schema_name NOT IN ('pg_catalog', 'information_schema', 'pg_toast');"

# Export olist_ecommerce schema (the existing data)
Write-Host ""
Write-Host "Exporting olist_ecommerce schema..." -ForegroundColor Yellow
docker exec $PG_CONTAINER pg_dump `
    -U ai `
    -d ai `
    --schema=olist_ecommerce `
    --no-owner `
    --no-acl `
    | Out-File -FilePath dumps/olist_ecommerce.sql -Encoding UTF8

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ olist_ecommerce schema exported successfully" -ForegroundColor Green
} else {
    Write-Host "⚠️  olist_ecommerce schema not found or empty" -ForegroundColor Yellow
}

# Export public schema (if any tables exist)
Write-Host "Exporting public schema..." -ForegroundColor Yellow
docker exec $PG_CONTAINER pg_dump `
    -U ai `
    -d ai `
    --schema=public `
    --no-owner `
    --no-acl `
    | Out-File -FilePath dumps/public_schema.sql -Encoding UTF8

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ public schema exported successfully" -ForegroundColor Green
} else {
    Write-Host "⚠️  public schema export failed" -ForegroundColor Yellow
}

# Show file sizes
Write-Host ""
Write-Host "Exported files:" -ForegroundColor Yellow
Get-ChildItem dumps/*.sql | Format-Table Name, @{Name="Size(KB)";Expression={[math]::Round($_.Length/1KB, 2)}}

# Show row counts
Write-Host ""
Write-Host "Row counts in PostgreSQL:" -ForegroundColor Yellow
docker exec $PG_CONTAINER psql -U ai -d ai -c @"
SELECT
    schemaname,
    tablename,
    n_tup_ins as row_count
FROM pg_stat_user_tables
ORDER BY schemaname, tablename;
"@

Write-Host ""
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "✅ Export complete!" -ForegroundColor Green
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Exported files:" -ForegroundColor Yellow
Write-Host "  - dumps/olist_ecommerce.sql" -ForegroundColor Yellow
Write-Host "  - dumps/public_schema.sql" -ForegroundColor Yellow
Write-Host ""
Write-Host "Next step: Run .\scripts\migration\3_import_to_doltgres.ps1" -ForegroundColor Cyan
