#!/bin/bash

###############################################################################
# Script 3: Import Data to Doltgres
# This script imports your analytics data into Doltgres
###############################################################################

echo "========================================="
echo "Step 3: Importing Data to Doltgres"
echo "========================================="

# Check if Doltgres container is running
if ! docker ps | grep -q doltgres-test; then
    echo "❌ Doltgres container not running"
    echo "Start it with: ./scripts/migration/1_test_doltgres.sh"
    exit 1
fi

echo "✅ Doltgres container found"

# Check if export files exist
if [ ! -f "dumps/analytics_schema.sql" ]; then
    echo "❌ Export file not found: dumps/analytics_schema.sql"
    echo "Run ./scripts/migration/2_export_postgres.sh first"
    exit 1
fi

echo "✅ Export files found"

# Copy dump file into Doltgres container
echo "Copying dump files to Doltgres container..."
docker cp dumps/analytics_schema.sql doltgres-test:/tmp/

if [ -f "dumps/analytics_knowledge.sql" ]; then
    docker cp dumps/analytics_knowledge.sql doltgres-test:/tmp/
fi

# Import schema
echo "Importing analytics schema..."
docker exec doltgres-test psql -U dolt -d postgres -f /tmp/analytics_schema.sql

if [ $? -eq 0 ]; then
    echo "✅ Analytics schema imported successfully"
else
    echo "❌ Failed to import analytics schema"
    echo "Check errors above. Some features might not be supported yet."
    exit 1
fi

# Import knowledge base
if [ -f "dumps/analytics_knowledge.sql" ]; then
    echo "Importing knowledge base..."
    docker exec doltgres-test psql -U dolt -d postgres -f /tmp/analytics_knowledge.sql

    if [ $? -eq 0 ]; then
        echo "✅ Knowledge base imported successfully"
    else
        echo "⚠️  Knowledge base import had errors"
    fi
fi

# Verify data
echo ""
echo "Verifying imported data..."
docker exec doltgres-test psql -U dolt -d postgres -c "
SELECT
    schemaname,
    tablename
FROM pg_tables
WHERE schemaname = 'analytics'
ORDER BY tablename;
"

# Show row counts
echo ""
echo "Row counts in Doltgres:"
docker exec doltgres-test psql -U dolt -d postgres -c "
SELECT 'daily_usage' as table_name, COUNT(*) as rows FROM analytics.daily_usage
UNION ALL
SELECT 'api_keys', COUNT(*) FROM analytics.api_keys
UNION ALL
SELECT 'top_users', COUNT(*) FROM analytics.top_users
UNION ALL
SELECT 'user_breakdown', COUNT(*) FROM analytics.user_breakdown;
"

# Commit the imported data
echo ""
echo "Creating initial Doltgres commit..."
docker exec doltgres-test psql -U dolt -d postgres -c "
SELECT DOLT_ADD('analytics.daily_usage', 'analytics.api_keys', 'analytics.top_users', 'analytics.user_breakdown');
SELECT DOLT_COMMIT('-m', 'Initial import from PostgreSQL - Analytics schema');
"

if [ $? -eq 0 ]; then
    echo "✅ Initial commit created"
else
    echo "⚠️  Failed to create commit"
fi

# Show commit history
echo ""
echo "Commit history:"
docker exec doltgres-test psql -U dolt -d postgres -c "SELECT * FROM dolt_log LIMIT 5;"

echo ""
echo "========================================="
echo "✅ Import complete!"
echo "========================================="
echo ""
echo "Your analytics data is now in Doltgres with version control!"
echo ""
echo "Test it:"
echo "  psql -h localhost -p 5433 -U dolt -d postgres"
echo "  SELECT * FROM analytics.daily_usage LIMIT 5;"
echo ""
echo "Next step: Run ./scripts/migration/4_verify_data.sql"
