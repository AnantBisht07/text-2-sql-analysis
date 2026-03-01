###############################################################################
# Script 2B: Export PostgreSQL AI Schema (PowerShell Version)
# This exports your ACTUAL working data from the 'ai' schema
###############################################################################

Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "Step 2: Exporting AI Schema (Real Data)" -ForegroundColor Cyan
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

# Export AI schema (the real working data)
Write-Host ""
Write-Host "Exporting AI schema..." -ForegroundColor Yellow
docker exec $PG_CONTAINER pg_dump `
    -U ai `
    -d ai `
    --schema=ai `
    --no-owner `
    --no-acl `
    | Out-File -FilePath dumps/ai_schema.sql -Encoding UTF8

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ AI schema exported successfully" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to export AI schema" -ForegroundColor Red
    exit 1
}

# Show file size
Write-Host ""
Write-Host "Exported file:" -ForegroundColor Yellow
Get-ChildItem dumps/ai_schema.sql | Format-Table Name, @{Name="Size(KB)";Expression={[math]::Round($_.Length/1KB, 2)}}

# Show what tables were exported
Write-Host ""
Write-Host "Tables in AI schema:" -ForegroundColor Yellow
docker exec $PG_CONTAINER psql -U ai -d ai -c @"
SELECT tablename, n_tup_ins as row_count
FROM pg_stat_user_tables
WHERE schemaname = 'ai'
ORDER BY tablename;
"@

Write-Host ""
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "✅ Export complete!" -ForegroundColor Green
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Exported file:" -ForegroundColor Yellow
Write-Host "  - dumps/ai_schema.sql" -ForegroundColor Yellow
Write-Host ""
Write-Host "This contains your ACTUAL working data!" -ForegroundColor Green
Write-Host ""
Write-Host "Next step: Import to Doltgres" -ForegroundColor Cyan
Write-Host "  .\scripts\migration\3_import_ai_to_doltgres.ps1" -ForegroundColor Cyan
