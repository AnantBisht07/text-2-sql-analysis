#!/bin/bash
# Query Gmail data directly from database

echo "=================================================="
echo "QUERYING GMAIL DATA FROM DOLTGRES"
echo "=================================================="
echo ""

# Find the most recent Gmail table
TABLE=$(docker exec doltgres-test psql -U postgres -d postgres -t -c "
    SELECT table_name
    FROM information_schema.tables
    WHERE table_name LIKE 'gmail_emails_%'
    ORDER BY table_name DESC
    LIMIT 1
" | xargs)

if [ -z "$TABLE" ]; then
    echo "No Gmail tables found!"
    exit 1
fi

echo "Most recent table: $TABLE"
echo ""

# Get table stats
echo "Table Statistics:"
echo "--------------------------------------------------"
docker exec doltgres-test psql -U postgres -d postgres -c "
    SELECT
        COUNT(*) as total_emails,
        COUNT(CASE WHEN is_unread THEN 1 END) as unread,
        MIN(date) as earliest,
        MAX(date) as latest
    FROM $TABLE
"

echo ""
echo "Latest 5 Emails:"
echo "--------------------------------------------------"
docker exec doltgres-test psql -U postgres -d postgres -c "
    SELECT
        LEFT(from_email, 40) as sender,
        LEFT(subject, 60) as subject,
        date,
        is_unread
    FROM $TABLE
    ORDER BY date DESC
    LIMIT 5
"

echo ""
echo "=================================================="
echo "Query Complete!"
echo "=================================================="
