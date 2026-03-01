"""
View Integration Knowledge Base Entries
Shows all saved actions and recent queries
"""
import os
import json
import psycopg2
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

db_config = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', 5433)),
    'database': os.getenv('DB_DATABASE', 'postgres'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASS', 'password')
}

def view_kb_entries(table_name, integration_name):
    """View KB entries for a specific integration"""
    print(f"\n{'='*80}")
    print(f"{integration_name.upper()} KNOWLEDGE BASE")
    print(f"{'='*80}\n")

    conn = psycopg2.connect(**db_config)
    cursor = conn.cursor()

    # Get total count
    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
    total = cursor.fetchone()[0]

    if total == 0:
        print(f"[INFO] No entries found in {table_name}")
        cursor.close()
        conn.close()
        return

    print(f"Total Entries: {total}\n")

    # Get recent entries
    cursor.execute(f"""
        SELECT
            id,
            action,
            use_case,
            result_summary,
            LENGTH(full_result) as full_result_size,
            success_count,
            categories,
            created_at,
            qdrant_point_id
        FROM {table_name}
        ORDER BY created_at DESC
        LIMIT 20
    """)

    rows = cursor.fetchall()

    for i, row in enumerate(rows, 1):
        id, action, use_case, summary, full_size, success_count, categories, created_at, qdrant_id = row

        print(f"[{i}] ID: {id}")
        print(f"    Action: {action}")
        print(f"    Use Case: {use_case[:100]}{'...' if len(use_case) > 100 else ''}")
        print(f"    Summary: {summary[:100] if summary else 'None'}{'...' if summary and len(summary) > 100 else ''}")
        print(f"    Full Result Size: {full_size} chars" if full_size else "    Full Result: None")
        print(f"    Success Count: {success_count}")
        print(f"    Categories: {categories}")
        print(f"    Created: {created_at}")
        print(f"    Qdrant Point ID: {qdrant_id[:20]}..." if qdrant_id else "    Qdrant Point ID: None")
        print()

    # Statistics
    print(f"\n{'='*80}")
    print("STATISTICS")
    print(f"{'='*80}\n")

    # Top actions
    cursor.execute(f"""
        SELECT action, COUNT(*), SUM(success_count)
        FROM {table_name}
        GROUP BY action
        ORDER BY SUM(success_count) DESC
        LIMIT 5
    """)

    print("Top Actions:")
    for action, count, total_success in cursor.fetchall():
        print(f"  - {action}: {count} entries, {total_success} total successes")

    # Recent queries (if categories exist)
    cursor.execute(f"""
        SELECT COUNT(*)
        FROM {table_name}
        WHERE categories LIKE '%recent_query%'
    """)
    recent_count = cursor.fetchone()[0]
    print(f"\nRecent Queries Saved: {recent_count}")

    # Full results
    cursor.execute(f"""
        SELECT COUNT(*)
        FROM {table_name}
        WHERE full_result IS NOT NULL AND LENGTH(full_result) > 0
    """)
    full_result_count = cursor.fetchone()[0]
    print(f"Entries with Full Content: {full_result_count}")

    cursor.close()
    conn.close()


def main():
    """Main function"""
    print("\n" + "="*80)
    print("INTEGRATION KNOWLEDGE BASE VIEWER")
    print("="*80)

    tables = [
        ('gmail_integration_knowledge', 'Gmail'),
        ('slack_integration_knowledge', 'Slack'),
        ('googledocs_integration_knowledge', 'Google Docs'),
        ('google_analytics_4_integration_knowledge', 'Google Analytics 4')
    ]

    for table_name, integration_name in tables:
        try:
            view_kb_entries(table_name, integration_name)
        except Exception as e:
            print(f"\n[ERROR] Failed to view {integration_name} KB: {e}\n")

    print("\n" + "="*80)
    print("[INFO] To view a specific entry's full content:")
    print("  python -c \"")
    print("  import psycopg2, os, json")
    print("  from dotenv import load_dotenv")
    print("  load_dotenv()")
    print("  conn = psycopg2.connect(host=os.getenv('DB_HOST'), port=int(os.getenv('DB_PORT')), ")
    print("                          database=os.getenv('DB_DATABASE'), user=os.getenv('DB_USER'), ")
    print("                          password=os.getenv('DB_PASS'))")
    print("  cursor = conn.cursor()")
    print("  cursor.execute('SELECT full_result FROM gmail_integration_knowledge WHERE id = 1')")
    print("  result = cursor.fetchone()[0]")
    print("  print(json.dumps(json.loads(result), indent=2) if result else 'No data')")
    print("  \"")
    print("="*80 + "\n")


if __name__ == "__main__":
    main()
