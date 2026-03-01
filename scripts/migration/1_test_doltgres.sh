#!/bin/bash

###############################################################################
# Script 1: Test Doltgres Setup
# This script sets up a test Doltgres container to verify compatibility
###############################################################################

echo "========================================="
echo "Step 1: Testing Doltgres Setup"
echo "========================================="

# Pull the official Doltgres image
echo "Pulling Doltgres Docker image..."
docker pull dolthub/doltgresql:latest

# Check if image was pulled
if [ $? -eq 0 ]; then
    echo "✅ Doltgres image pulled successfully"
else
    echo "❌ Failed to pull Doltgres image"
    exit 1
fi

# Stop and remove existing test container if it exists
echo "Cleaning up any existing test containers..."
docker stop doltgres-test 2>/dev/null
docker rm doltgres-test 2>/dev/null

# Create test Doltgres container
echo "Starting Doltgres test container on port 5433..."
docker run -d \
  --name doltgres-test \
  -p 5433:5432 \
  -e DOLT_PASSWORD=password \
  -v doltgres-test-data:/var/lib/doltgres \
  dolthub/doltgresql:latest

# Wait for container to be ready
echo "Waiting for Doltgres to start..."
sleep 10

# Check if container is running
if docker ps | grep -q doltgres-test; then
    echo "✅ Doltgres container is running"
else
    echo "❌ Doltgres container failed to start"
    echo "Check logs with: docker logs doltgres-test"
    exit 1
fi

# Test connection
echo "Testing connection to Doltgres..."
docker exec doltgres-test psql -U dolt -d postgres -c "SELECT version();"

if [ $? -eq 0 ]; then
    echo "✅ Successfully connected to Doltgres"
else
    echo "❌ Failed to connect to Doltgres"
    exit 1
fi

# Test version control features
echo "Testing version control features..."
docker exec doltgres-test psql -U dolt -d postgres -c "
CREATE TABLE test_vc (id SERIAL PRIMARY KEY, data TEXT);
INSERT INTO test_vc (data) VALUES ('test data');
SELECT DOLT_ADD('test_vc');
SELECT DOLT_COMMIT('-m', 'Test commit');
SELECT * FROM dolt_log;
"

if [ $? -eq 0 ]; then
    echo "✅ Version control features working"
else
    echo "❌ Version control features not working"
    exit 1
fi

echo ""
echo "========================================="
echo "✅ Doltgres test setup complete!"
echo "========================================="
echo ""
echo "Doltgres is running on: localhost:5433"
echo "Username: dolt"
echo "Password: password"
echo ""
echo "Connect with: psql -h localhost -p 5433 -U dolt -d postgres"
echo ""
echo "Next step: Run ./scripts/migration/2_export_postgres.sh"
