#!/bin/bash
# Delete all Google Analytics tables from Doltgres

echo "========================================="
echo "DELETING ALL GOOGLE ANALYTICS DATA"
echo "========================================="

# Get all GA report tables
GA_TABLES=$(docker exec -i doltgres bash -c "PGPASSWORD=password psql -h localhost -U postgres -d postgres -t -c \"SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'ga_report_%'\"")

echo ""
echo "Found GA tables to delete:"
echo "$GA_TABLES"
echo ""

# Delete each table
for table in $GA_TABLES; do
    echo "Deleting table: $table"
    docker exec -i doltgres bash -c "PGPASSWORD=password psql -h localhost -U postgres -d postgres -c 'DROP TABLE IF EXISTS \"$table\" CASCADE;'"
done

echo ""
echo "========================================="
echo "DELETION COMPLETE"
echo "========================================="
echo ""

# Verify deletion
echo "Remaining GA tables:"
docker exec -i doltgres bash -c "PGPASSWORD=password psql -h localhost -U postgres -d postgres -c \"SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'ga_report_%'\""
