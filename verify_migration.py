"""
Verify the full_result column migration
"""
import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

db_config = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', 5433)),
    'database': os.getenv('DB_DATABASE', 'postgres'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASS', 'password')
}

print("="*80)
print("VERIFYING MIGRATION: full_result column")
print("="*80)

try:
    conn = psycopg2.connect(**db_config)
    cursor = conn.cursor()

    tables = [
        'gmail_integration_knowledge',
        'slack_integration_knowledge',
        'googledocs_integration_knowledge',
        'google_analytics_4_integration_knowledge'
    ]

    print("\nChecking for 'full_result' column in KB tables:\n")

    all_good = True
    for table in tables:
        cursor.execute("""
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_name = %s
            AND column_name = 'full_result'
        """, (table,))

        result = cursor.fetchone()

        if result:
            print(f"[OK] {table}")
            print(f"     - Column: {result[0]}")
            print(f"     - Type: {result[1]}")
            print(f"     - Nullable: {result[2]}")
        else:
            print(f"[FAIL] {table} - Column not found!")
            all_good = False

    print("\n" + "="*80)
    if all_good:
        print("[SUCCESS] All full_result columns verified! Migration complete.")
        print("\nYou can now use:")
        print("  - kb_manager.save_action(full_result=json.dumps(data))")
        print("  - kb_manager.save_recent_query(full_result=data)")
    else:
        print("[WARNING] Some columns may be missing. Check above.")
    print("="*80)

    cursor.close()
    conn.close()

except Exception as e:
    print(f"\n[ERROR] {e}")
    exit(1)
