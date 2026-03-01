#!/bin/bash

###############################################################################
# Script 5: Switch to Doltgres in Production
# This script switches your production deployment to use Doltgres
###############################################################################

echo "========================================="
echo "Step 5: Switching to Doltgres Production"
echo "========================================="
echo ""
echo "⚠️  WARNING: This will:"
echo "  1. Stop your current PostgreSQL database"
echo "  2. Start Doltgres on port 5432"
echo "  3. Restart all services"
echo ""
read -p "Have you verified data integrity? (yes/no): " confirm

if [ "$confirm" != "yes" ]; then
    echo "❌ Aborted. Please run verification first:"
    echo "   psql -h localhost -p 5433 -U dolt -d postgres -f scripts/migration/4_verify_data.sql"
    exit 1
fi

echo ""
read -p "Have you backed up your PostgreSQL data? (yes/no): " backup_confirm

if [ "$backup_confirm" != "yes" ]; then
    echo "❌ Aborted. Please backup first:"
    echo "   docker exec text-2-sql_openanalyst-main-db-1 pg_dump -U postgres postgres > backup_$(date +%Y%m%d).sql"
    exit 1
fi

echo ""
echo "✅ Proceeding with migration..."
echo ""

# Stop current services
echo "Stopping current services..."
docker-compose down

if [ $? -eq 0 ]; then
    echo "✅ Current services stopped"
else
    echo "❌ Failed to stop services"
    exit 1
fi

# Backup current docker-compose.yml
echo "Backing up docker-compose.yml..."
cp docker-compose.yml docker-compose.yml.postgresql.backup

if [ $? -eq 0 ]; then
    echo "✅ Backup created: docker-compose.yml.postgresql.backup"
else
    echo "❌ Failed to backup docker-compose.yml"
    exit 1
fi

# Use Doltgres compose file
echo "Switching to Doltgres configuration..."
cp docker-compose.doltgres.yml docker-compose.yml

if [ $? -eq 0 ]; then
    echo "✅ Switched to Doltgres configuration"
else
    echo "❌ Failed to switch configuration"
    exit 1
fi

# Create Doltgres volume from test data
echo "Copying test data to production volume..."
docker volume create doltgres_data

# Copy data from test container
docker run --rm \
    -v doltgres-test-data:/source \
    -v doltgres_data:/dest \
    alpine sh -c "cp -av /source/. /dest/"

if [ $? -eq 0 ]; then
    echo "✅ Data copied to production volume"
else
    echo "⚠️  Failed to copy data. Will start fresh."
fi

# Start services with Doltgres
echo "Starting services with Doltgres..."
docker-compose up -d

if [ $? -eq 0 ]; then
    echo "✅ Services started with Doltgres"
else
    echo "❌ Failed to start services"
    echo "Reverting to PostgreSQL..."
    cp docker-compose.yml.postgresql.backup docker-compose.yml
    docker-compose up -d
    exit 1
fi

# Wait for services to be ready
echo "Waiting for services to be ready..."
sleep 15

# Verify Doltgres is running
echo "Verifying Doltgres..."
docker exec doltgres-production psql -U postgres -d postgres -c "SELECT version();"

if [ $? -eq 0 ]; then
    echo "✅ Doltgres is running"
else
    echo "❌ Doltgres failed to start"
    exit 1
fi

# Check data is accessible
echo "Checking analytics data..."
docker exec doltgres-production psql -U postgres -d postgres -c "SELECT COUNT(*) FROM analytics.daily_usage;"

if [ $? -eq 0 ]; then
    echo "✅ Analytics data accessible"
else
    echo "❌ Analytics data not accessible"
    exit 1
fi

# Show status
echo ""
docker-compose ps

echo ""
echo "========================================="
echo "✅ Migration Complete!"
echo "========================================="
echo ""
echo "Your system is now running on Doltgres!"
echo ""
echo "Services:"
echo "  - Doltgres Database: localhost:5432"
echo "  - Text2SQL API: http://localhost:8001"
echo "  - AgentOS: http://localhost:8000"
echo ""
echo "Test version control:"
echo "  docker exec doltgres-production psql -U postgres -d postgres"
echo "  SELECT * FROM dolt_log;"
echo ""
echo "Rollback if needed:"
echo "  docker-compose down"
echo "  cp docker-compose.yml.postgresql.backup docker-compose.yml"
echo "  docker-compose up -d"
echo ""
