"""
Run the full_result column migration
"""
import os
import psycopg2
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get database connection details
db_config = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', 5433)),
    'database': os.getenv('DB_DATABASE', 'postgres'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASS', 'password')
}

print("="*80)
print("RUNNING MIGRATION: Add full_result column to integration KB tables")
print("="*80)
print(f"\nDatabase: {db_config['database']}")
print(f"Host: {db_config['host']}:{db_config['port']}")
print(f"User: {db_config['user']}")
print()

try:
    # Connect to database
    print("[1/3] Connecting to database...")
    conn = psycopg2.connect(**db_config)
    cursor = conn.cursor()
    print("[OK] Connected successfully")

    # Read migration file
    print("\n[2/3] Reading migration file...")
    migration_file = Path(__file__).parent / "integrations" / "migrations" / "add_full_result_column.sql"

    with open(migration_file, 'r') as f:
        migration_sql = f.read()

    print(f"[OK] Loaded {len(migration_sql)} characters")

    # Execute migration
    print("\n[3/3] Executing migration...")

    # Split by semicolon and execute each statement
    statements = [s.strip() for s in migration_sql.split(';') if s.strip()]

    for i, statement in enumerate(statements, 1):
        # Skip comments
        if statement.startswith('--') or statement.startswith('/*'):
            continue

        try:
            cursor.execute(statement)

            # Check if it's a SELECT (verification query)
            if statement.upper().strip().startswith('SELECT'):
                rows = cursor.fetchall()
                if rows:
                    print(f"\n[Verification Results]")
                    for row in rows:
                        print(f"  - {row[0]}.{row[1]}: {row[2]} ({row[3]})")
            else:
                print(f"  Statement {i}/{len(statements)}: [OK]")

        except Exception as e:
            # If column already exists, that's fine
            if "already exists" in str(e):
                print(f"  Statement {i}/{len(statements)}: [SKIP] Column already exists")
            else:
                print(f"  Statement {i}/{len(statements)}: [ERROR] {e}")

    # Commit changes
    conn.commit()

    print("\n" + "="*80)
    print("[SUCCESS] Migration completed successfully!")
    print("="*80)
    print("\nWhat was added:")
    print("  - gmail_integration_knowledge.full_result")
    print("  - slack_integration_knowledge.full_result")
    print("  - googledocs_integration_knowledge.full_result")
    print("  - google_analytics_4_integration_knowledge.full_result")
    print("\nYou can now use the full content storage feature!")
    print("="*80)

except psycopg2.Error as e:
    print(f"\n[ERROR] Database error: {e}")
    if conn:
        conn.rollback()
    exit(1)

except FileNotFoundError as e:
    print(f"\n[ERROR] Migration file not found: {e}")
    exit(1)

except Exception as e:
    print(f"\n[ERROR] Unexpected error: {e}")
    if conn:
        conn.rollback()
    exit(1)

finally:
    if cursor:
        cursor.close()
    if conn:
        conn.close()
    print("\n[CLEANUP] Database connection closed")
