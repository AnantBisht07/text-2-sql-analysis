###############################################################################
# Script 1: Test Doltgres Setup (PowerShell Version)
# This script sets up a test Doltgres container to verify compatibility
###############################################################################

Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "Step 1: Testing Doltgres Setup" -ForegroundColor Cyan
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""

# Pull the official Doltgres image
Write-Host "Pulling Doltgres Docker image..." -ForegroundColor Yellow
docker pull dolthub/doltgresql:latest

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Doltgres image pulled successfully" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to pull Doltgres image" -ForegroundColor Red
    exit 1
}

# Stop and remove existing test container if it exists
Write-Host "Cleaning up any existing test containers..." -ForegroundColor Yellow
docker stop doltgres-test 2>$null
docker rm doltgres-test 2>$null
docker volume rm doltgres-test-data 2>$null

# Create test Doltgres container
Write-Host "Starting Doltgres test container on port 5433..." -ForegroundColor Yellow
docker run -d `
  --name doltgres-test `
  -p 5433:5432 `
  -e DOLT_PASSWORD=password `
  -v doltgres-test-data:/var/lib/doltgres `
  dolthub/doltgresql:latest

# Wait for container to be ready
Write-Host "Waiting for Doltgres to start..." -ForegroundColor Yellow
Start-Sleep -Seconds 10

# Check if container is running
$running = docker ps --filter "name=doltgres-test" --format "{{.Names}}"
if ($running -eq "doltgres-test") {
    Write-Host "✅ Doltgres container is running" -ForegroundColor Green
} else {
    Write-Host "❌ Doltgres container failed to start" -ForegroundColor Red
    Write-Host "Check logs with: docker logs doltgres-test" -ForegroundColor Yellow
    exit 1
}

# Test connection
Write-Host "Testing connection to Doltgres..." -ForegroundColor Yellow
docker exec -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres -c "SELECT version();"

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Successfully connected to Doltgres" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to connect to Doltgres" -ForegroundColor Red
    exit 1
}

# Test version control features
Write-Host "Testing version control features..." -ForegroundColor Yellow
docker exec -e PGPASSWORD=password doltgres-test psql -h 127.0.0.1 -U postgres -d postgres -c @"
DROP TABLE IF EXISTS test_vc;
CREATE TABLE test_vc (id SERIAL PRIMARY KEY, data TEXT);
INSERT INTO test_vc (data) VALUES ('test data');
SELECT DOLT_ADD('test_vc');
SELECT DOLT_COMMIT('-m', 'Test commit');
SELECT * FROM dolt_log;
"@

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Version control features working" -ForegroundColor Green
} else {
    Write-Host "❌ Version control features not working" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "✅ Doltgres test setup complete!" -ForegroundColor Green
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Doltgres is running on: localhost:5433" -ForegroundColor Yellow
Write-Host "Username: postgres" -ForegroundColor Yellow
Write-Host "Password: password" -ForegroundColor Yellow
Write-Host ""
Write-Host "Connect with: docker exec -it doltgres-test psql -h 127.0.0.1 -U postgres -d postgres" -ForegroundColor Cyan
Write-Host ""
Write-Host "Next step: Run .\scripts\migration\2_export_postgres.ps1" -ForegroundColor Cyan
