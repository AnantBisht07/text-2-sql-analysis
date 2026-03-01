#!/bin/bash

###############################################################################
# Script 2: Export PostgreSQL Analytics Schema
# This script exports your analytics data from PostgreSQL
###############################################################################

echo "========================================="
echo "Step 2: Exporting PostgreSQL Data"
echo "========================================="

# Create dumps directory
mkdir -p dumps

# Get container name
PG_CONTAINER="text-2-sql_openanalyst-main-db-1"

# Check if PostgreSQL container is running
if ! docker ps | grep -q "$PG_CONTAINER"; then
    echo "❌ PostgreSQL container not running"
    echo "Start it with: docker-compose up -d db"
    exit 1
fi

echo "✅ PostgreSQL container found"

# Export analytics schema only
echo "Exporting analytics schema..."
docker exec $PG_CONTAINER pg_dump \
    -U postgres \
    -d postgres \
    --schema=analytics \
    --no-owner \
    --no-acl \
    > dumps/analytics_schema.sql

if [ $? -eq 0 ]; then
    echo "✅ Analytics schema exported successfully"
else
    echo "❌ Failed to export analytics schema"
    exit 1
fi

# Export knowledge base table
echo "Exporting knowledge base..."
docker exec $PG_CONTAINER pg_dump \
    -U postgres \
    -d postgres \
    -t analytics.analytics_knowledge \
    --no-owner \
    --no-acl \
    > dumps/analytics_knowledge.sql

if [ $? -eq 0 ]; then
    echo "✅ Knowledge base exported successfully"
else
    echo "⚠️  Knowledge base export failed (might not exist yet)"
fi

# Show file sizes
echo ""
echo "Exported files:"
ls -lh dumps/

# Show row counts
echo ""
echo "Row counts in PostgreSQL:"
docker exec $PG_CONTAINER psql -U postgres -d postgres -c "
SELECT
    schemaname,
    tablename,
    n_tup_ins as row_count
FROM pg_stat_user_tables
WHERE schemaname = 'analytics'
ORDER BY tablename;
"

echo ""
echo "========================================="
echo "✅ Export complete!"
echo "========================================="
echo ""
echo "Exported files:"
echo "  - dumps/analytics_schema.sql"
echo "  - dumps/analytics_knowledge.sql"
echo ""
echo "Next step: Run ./scripts/migration/3_import_to_doltgres.sh"
