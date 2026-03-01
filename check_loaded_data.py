#!/usr/bin/env python3
"""
Check what data has been loaded into the database
"""
import os
import psycopg2
from dotenv import load_dotenv
from pathlib import Path

# Load environment
project_root = Path(__file__).parent
load_dotenv(project_root / '.env')

print("=" * 80)
print("CHECKING LOADED GMAIL DATA IN DATABASE")
print("=" * 80)
print()

try:
    # Connect to database
    conn = psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=int(os.getenv('DB_PORT', 5433)),
        database=os.getenv('DB_DATABASE', 'postgres'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASS', 'password')
    )

    cursor = conn.cursor()

    # Step 1: List all gmail_emails tables
    print("[Step 1] Finding all Gmail tables...")
    print()

    cursor.execute("""
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
        AND table_name LIKE 'gmail_emails_%'
        ORDER BY table_name DESC
    """)

    tables = cursor.fetchall()

    if not tables:
        print("[WARN] No Gmail tables found in database!")
        print("       Data may not have been loaded yet.")
        exit(0)

    print(f"[OK] Found {len(tables)} Gmail table(s):")
    print()
    for table_row in tables:
        table_name = table_row[0] if isinstance(table_row, tuple) else table_row
        print(f"  - {table_name}")
    print()

    # Step 2: Show stats for each table
    print("=" * 80)
    print("[Step 2] Table Statistics")
    print("=" * 80)
    print()

    for table_row in tables:
        table_name = table_row[0] if isinstance(table_row, tuple) else table_row
        print(f"Table: {table_name}")
        print("-" * 80)

        # Count rows
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        row_count = cursor.fetchone()[0]
        print(f"  Total Rows: {row_count:,}")

        # Get date range
        cursor.execute(f"""
            SELECT
                MIN(date) as earliest_email,
                MAX(date) as latest_email,
                COUNT(CASE WHEN is_unread THEN 1 END) as unread_count,
                COUNT(CASE WHEN is_sent THEN 1 END) as sent_count
            FROM {table_name}
        """)
        stats = cursor.fetchone()
        earliest, latest, unread, sent = stats

        print(f"  Earliest Email: {earliest}")
        print(f"  Latest Email: {latest}")
        print(f"  Unread Emails: {unread:,}")
        print(f"  Sent Emails: {sent:,}")

        # Get last sync time
        cursor.execute(f"SELECT MAX(last_synced_at) FROM {table_name}")
        last_sync = cursor.fetchone()[0]
        print(f"  Last Synced: {last_sync}")

        print()

    # Step 3: Show sample data from the most recent table
    print("=" * 80)
    print("[Step 3] Sample Data (Latest 5 Emails)")
    print("=" * 80)
    print()

    latest_table = tables[0][0]  # First table (most recent)
    print(f"From table: {latest_table}")
    print()

    cursor.execute(f"""
        SELECT
            email_id,
            from_email,
            subject,
            date,
            is_unread,
            snippet
        FROM {latest_table}
        ORDER BY date DESC
        LIMIT 5
    """)

    rows = cursor.fetchall()

    for idx, row in enumerate(rows, 1):
        email_id, from_email, subject, date, is_unread, snippet = row
        print(f"{idx}. ID: {email_id}")
        print(f"   From: {from_email}")
        print(f"   Subject: {subject}")
        print(f"   Date: {date}")
        print(f"   Unread: {is_unread}")
        if snippet:
            print(f"   Snippet: {snippet[:100]}...")
        else:
            print(f"   Snippet: (empty)")
        print()

    # Step 4: Check session state
    print("=" * 80)
    print("[Step 4] Session State")
    print("=" * 80)
    print()

    cursor.execute("""
        SELECT session_id, user_email, total_emails, last_synced_at, created_at
        FROM session_states
        WHERE current_table IS NOT NULL
        ORDER BY last_synced_at DESC
        LIMIT 5
    """)

    sessions = cursor.fetchall()

    if sessions:
        print(f"[OK] Found {len(sessions)} active session(s):")
        print()
        for session_id, user_email, total_emails, last_synced, created in sessions:
            print(f"  Session: {session_id}")
            print(f"    User: {user_email}")
            print(f"    Total Emails: {total_emails:,}")
            print(f"    Last Synced: {last_synced}")
            print(f"    Created: {created}")
            print()
    else:
        print("[WARN] No session states found")
        print()

    cursor.close()
    conn.close()

    print("=" * 80)
    print("[SUCCESS] Data verification complete!")
    print("=" * 80)

except psycopg2.OperationalError as e:
    print(f"[ERROR] Database connection failed: {e}")
    print()
    print("Make sure the database is running:")
    print("  docker ps | grep doltgres")

except Exception as e:
    print(f"[ERROR] Unexpected error: {e}")
    import traceback
    traceback.print_exc()
