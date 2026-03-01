#!/usr/bin/env python3
"""Check all data in Doltgres"""
import psycopg

conn = psycopg.connect(
    host='doltgres-test',
    port=5432,
    user='postgres',
    password='password',
    dbname='postgres'
)
cursor = conn.cursor()

# Get all schemas
cursor.execute("""
    SELECT schema_name
    FROM information_schema.schemata
    WHERE schema_name NOT IN ('information_schema', 'pg_catalog', 'pg_toast')
    ORDER BY schema_name
""")
schemas = [row[0] for row in cursor.fetchall()]

print("=" * 80)
print("DOLTGRES DATABASE INVENTORY")
print("=" * 80)

for schema in schemas:
    print(f"\n📁 Schema: {schema}")
    print("-" * 80)

    # Get tables in schema
    cursor.execute("""
        SELECT tablename
        FROM pg_tables
        WHERE schemaname = %s
        AND tablename NOT LIKE 'dolt_%%'
        ORDER BY tablename
    """, (schema,))

    tables = [row[0] for row in cursor.fetchall()]

    if not tables:
        print("  (no tables)")
        continue

    for table in tables:
        # Get row count
        try:
            cursor.execute(f'SELECT COUNT(*) FROM {schema}.{table}')
            count = cursor.fetchone()[0]
        except:
            count = "ERROR"

        # Get columns
        cursor.execute("""
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = %s AND table_name = %s
            ORDER BY ordinal_position
        """, (schema, table))
        cols = cursor.fetchall()

        print(f"\n  📊 Table: {table}")
        print(f"     Rows: {count}")
        print(f"     Columns: {', '.join([f'{c[0]} ({c[1]})' for c in cols[:5]])}")
        if len(cols) > 5:
            print(f"              ... and {len(cols) - 5} more")

        # Sample data
        if count > 0 and count != "ERROR":
            try:
                cursor.execute(f'SELECT * FROM {schema}.{table} LIMIT 2')
                rows = cursor.fetchall()
                if rows:
                    print(f"     Sample: {rows[0][:3]}...")
            except:
                pass

print("\n" + "=" * 80)
cursor.close()
conn.close()
