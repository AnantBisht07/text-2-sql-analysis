"""
Create integration KB tables with full_result column
"""
import os
import psycopg2
from pathlib import Path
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
print("CREATING INTEGRATION KB TABLES (with full_result column)")
print("="*80)
print(f"\nDatabase: {db_config['database']}")
print(f"Host: {db_config['host']}:{db_config['port']}")
print()

try:
    # Connect
    print("[1/3] Connecting to database...")
    conn = psycopg2.connect(**db_config)
    cursor = conn.cursor()
    print("[OK] Connected")

    # Read SQL file
    print("\n[2/3] Reading create_kb_tables.sql...")
    sql_file = Path(__file__).parent / "integrations" / "create_kb_tables.sql"

    with open(sql_file, 'r') as f:
        sql_content = f.read()

    print(f"[OK] Loaded {len(sql_content)} characters")

    # Execute
    print("\n[3/3] Creating tables...")

    # Split by semicolon and execute each statement
    statements = [s.strip() for s in sql_content.split(';') if s.strip()]

    created_tables = []
    created_indexes = []
    created_views = []
    created_comments = []

    for i, statement in enumerate(statements, 1):
        # Skip pure comments
        if not statement or statement.startswith('--'):
            continue

        try:
            cursor.execute(statement)

            # Track what was created
            statement_upper = statement.upper()
            if 'CREATE TABLE' in statement_upper and 'IF NOT EXISTS' in statement_upper:
                table_name = statement.split('(')[0].split()[-1].strip()
                created_tables.append(table_name)
                print(f"  [TABLE] {table_name}")

            elif 'CREATE INDEX' in statement_upper:
                idx_name = statement.split('ON')[0].split()[-1].strip()
                created_indexes.append(idx_name)

            elif 'CREATE OR REPLACE VIEW' in statement_upper:
                view_name = statement.split('AS')[0].split()[-1].strip()
                created_views.append(view_name)
                print(f"  [VIEW] {view_name}")

            elif 'COMMENT ON' in statement_upper:
                created_comments.append(True)

        except Exception as e:
            # If already exists, that's OK
            if "already exists" in str(e).lower():
                print(f"  [SKIP] Statement {i} - already exists")
            else:
                print(f"  [WARN] Statement {i}: {e}")

    # Commit
    conn.commit()

    print("\n" + "="*80)
    print("[SUCCESS] Integration KB tables created!")
    print("="*80)

    print(f"\nTables created: {len(created_tables)}")
    for table in created_tables:
        print(f"  - {table}")

    print(f"\nIndexes created: {len(created_indexes)}")
    print(f"Views created: {len(created_views)}")
    print(f"Comments created: {len(created_comments)}")

    # Verify full_result column
    print("\n" + "="*80)
    print("VERIFYING full_result COLUMN")
    print("="*80)

    tables_to_check = [
        'gmail_integration_knowledge',
        'slack_integration_knowledge',
        'googledocs_integration_knowledge',
        'google_analytics_4_integration_knowledge'
    ]

    all_good = True
    for table in tables_to_check:
        cursor.execute("""
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_name = %s
            AND column_name = 'full_result'
        """, (table,))

        result = cursor.fetchone()
        if result:
            print(f"[OK] {table}.full_result ({result[1]})")
        else:
            print(f"[FAIL] {table} - full_result column not found!")
            all_good = False

    print("\n" + "="*80)
    if all_good:
        print("[SUCCESS] All tables have full_result column!")
        print("\nYou can now use:")
        print("  kb_manager.save_action(full_result=json.dumps(data))")
        print("  kb_manager.save_recent_query(full_result=data)")
        print("\nEmbeddings will be generated from FULL CONTENT (not just summary)")
    else:
        print("[ERROR] Some tables are missing full_result column")
    print("="*80)

    cursor.close()
    conn.close()

except FileNotFoundError as e:
    print(f"\n[ERROR] File not found: {e}")
    exit(1)

except psycopg2.Error as e:
    print(f"\n[ERROR] Database error: {e}")
    if conn:
        conn.rollback()
    exit(1)

except Exception as e:
    print(f"\n[ERROR] Unexpected error: {e}")
    import traceback
    traceback.print_exc()
    if conn:
        conn.rollback()
    exit(1)
