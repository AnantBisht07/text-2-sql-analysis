"""
Check where Northwind data is located.
"""
import psycopg2

DB_CONFIG = {
    'host': 'localhost',
    'port': 5433,
    'dbname': 'postgres',
    'user': 'postgres',
    'password': 'password'
}

print("\n" + "="*80)
print("CHECKING NORTHWIND DATA LOCATION")
print("="*80)

try:
    conn = psycopg2.connect(**DB_CONFIG)
    cursor = conn.cursor()

    # Check all schemas
    print("\n[1] ALL SCHEMAS:")
    cursor.execute("""
        SELECT schema_name
        FROM information_schema.schemata
        WHERE schema_name NOT LIKE 'pg_%'
        AND schema_name NOT IN ('information_schema', 'dolt%')
        ORDER BY schema_name;
    """)
    schemas = [row[0] for row in cursor.fetchall()]
    for schema in schemas:
        print(f"  - {schema}")

    # Check tables in each schema
    print("\n[2] TABLES IN EACH SCHEMA:")
    for schema in schemas:
        cursor.execute(f"""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = '{schema}'
            AND table_type = 'BASE TABLE'
            ORDER BY table_name;
        """)
        tables = [row[0] for row in cursor.fetchall()]
        print(f"\n  Schema: {schema}")
        print(f"  Tables ({len(tables)}): {', '.join(tables[:10])}")
        if len(tables) > 10:
            print(f"  ... and {len(tables) - 10} more")

    # Look specifically for customers table
    print("\n[3] LOOKING FOR 'customers' TABLE:")
    cursor.execute("""
        SELECT table_schema, table_name
        FROM information_schema.tables
        WHERE table_name = 'customers';
    """)
    results = cursor.fetchall()
    if results:
        for schema, table in results:
            print(f"  Found: {schema}.{table}")

            # Check row count
            cursor.execute(f"SELECT COUNT(*) FROM {schema}.{table};")
            count = cursor.fetchone()[0]
            print(f"  Rows: {count}")
    else:
        print("  [NOT FOUND] customers table does not exist!")

    # Check what DEFAULT_DATASET is set to
    print("\n[4] CURRENT DEFAULT_DATASET:")
    with open('datasets/registry.py', 'r', encoding='utf-8') as f:
        for line in f:
            if 'DEFAULT_DATASET' in line and not line.strip().startswith('#'):
                print(f"  {line.strip()}")

    # Check if container was restarted
    print("\n[5] CONTAINER STATUS:")
    import subprocess
    result = subprocess.run(['docker', 'ps', '--format', '{{.Names}}\t{{.Status}}', '--filter', 'name=text2sql'],
                          capture_output=True, text=True)
    print(f"  {result.stdout.strip()}")

    cursor.close()
    conn.close()

    print("\n" + "="*80)
    print("DIAGNOSIS:")
    print("="*80)

    if not results:
        print("\n[PROBLEM] Northwind data NOT found in database!")
        print("\nPossible causes:")
        print("1. Data was loaded to wrong database")
        print("2. Schema not created")
        print("3. Load script failed")
        print("\nSolution:")
        print("- Reload Northwind: python load_northwind_simple.py")
    else:
        print("\n[OK] Northwind data exists")
        print(f"\nLocation: {results[0][0]}.{results[0][1]}")
        print("\nNext steps:")
        print("1. Restart container: docker restart text2sql-app")
        print("2. Test query again")

    print("="*80 + "\n")

except Exception as e:
    print(f"\n[ERROR] {e}\n")
