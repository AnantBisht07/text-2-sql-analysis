"""
Check if integration KB tables exist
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
print("CHECKING INTEGRATION KB TABLES")
print("="*80)

try:
    conn = psycopg2.connect(**db_config)
    cursor = conn.cursor()

    # Check all tables in database
    cursor.execute("""
        SELECT schemaname, tablename
        FROM pg_tables
        WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
        ORDER BY schemaname, tablename
    """)

    tables = cursor.fetchall()

    print(f"\nFound {len(tables)} tables:\n")

    kb_tables = []
    for schema, table in tables:
        if 'knowledge' in table or 'kb' in table:
            kb_tables.append((schema, table))
            print(f"[KB] {schema}.{table}")
        else:
            print(f"     {schema}.{table}")

    if not kb_tables:
        print("\n" + "="*80)
        print("[INFO] No integration KB tables found!")
        print("="*80)
        print("\nYou need to create the tables first:")
        print("  1. Run: psql -U postgres -d postgres -p 5433 -h localhost")
        print("  2. Execute: \\i integrations/create_kb_tables.sql")
        print("\nOr use Python:")
        print("  python -c \"")
        print("  from db.demo_db import demo_db")
        print("  with open('integrations/create_kb_tables.sql') as f:")
        print("      sql = f.read()")
        print("      with demo_db.Session() as session:")
        print("          session.execute(sql)")
        print("          session.commit()")
        print("  print('[OK] Tables created!')\"")
    else:
        print(f"\n[INFO] Found {len(kb_tables)} KB tables")

        # Show columns for each KB table
        for schema, table in kb_tables:
            print(f"\n{schema}.{table} columns:")
            cursor.execute(f"""
                SELECT column_name, data_type
                FROM information_schema.columns
                WHERE table_schema = '{schema}'
                AND table_name = '{table}'
                ORDER BY ordinal_position
            """)
            cols = cursor.fetchall()
            for col_name, col_type in cols:
                marker = "[NEW]" if col_name == "full_result" else "     "
                print(f"  {marker} {col_name}: {col_type}")

    cursor.close()
    conn.close()

except Exception as e:
    print(f"\n[ERROR] {e}")
    import traceback
    traceback.print_exc()
    exit(1)
