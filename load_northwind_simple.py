"""
Simplified Northwind Loader for Doltgres
Extracts only CREATE TABLE and INSERT statements.
"""

from sqlalchemy import create_engine, text
from pathlib import Path
import re

from db.url import get_db_url

def load_northwind_to_doltgres():
    """Load Northwind data into Doltgres."""

    db_url = get_db_url()
    engine = create_engine(db_url)

    # Read the SQL file
    sql_path = Path("datasets/northwind/data/northwind.sql")
    sql_content = sql_path.read_text()

    print("=" * 60)
    print("Loading Northwind into Doltgres")
    print("=" * 60)

    # Step 1: Create schema
    print("\n[1/3] Creating schema...")
    with engine.connect() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS northwind"))
        conn.commit()
    print("✓ Schema created")

    # Step 2: Extract and execute CREATE TABLE statements
    print("\n[2/3] Creating tables...")

    # Find all CREATE TABLE statements
    create_pattern = r'CREATE TABLE\s+(\w+)\s*\((.*?)\);'
    creates = re.findall(create_pattern, sql_content, re.DOTALL | re.IGNORECASE)

    tables_created = 0
    with engine.connect() as conn:
        conn.execute(text("SET search_path TO northwind"))

        for table_name, table_def in creates:
            # Remove ALTER TABLE statements from table definition
            table_def_clean = re.sub(r'ALTER TABLE.*?;', '', table_def, flags=re.DOTALL)

            create_sql = f"CREATE TABLE IF NOT EXISTS {table_name} ({table_def});"

            try:
                conn.execute(text(create_sql))
                tables_created += 1
                print(f"  ✓ Created table: {table_name}")
            except Exception as e:
                print(f"  ✗ Failed to create {table_name}: {str(e)[:100]}")

        conn.commit()

    print(f"\n✓ Created {tables_created} tables")

    # Step 3: Extract and execute INSERT statements
    print("\n[3/3] Loading data...")

    # Find all INSERT statements
    insert_pattern = r"(INSERT INTO\s+\w+.*?;)"
    inserts = re.findall(insert_pattern, sql_content, re.DOTALL | re.IGNORECASE)

    rows_inserted = 0
    errors = 0

    with engine.connect() as conn:
        conn.execute(text("SET search_path TO northwind"))

        for i, insert_stmt in enumerate(inserts):
            try:
                conn.execute(text(insert_stmt))
                rows_inserted += 1

                if rows_inserted % 100 == 0:
                    print(f"  Processed {rows_inserted} INSERT statements...")

            except Exception as e:
                errors += 1
                if errors <= 5:
                    print(f"  Warning: INSERT error: {str(e)[:80]}...")

        conn.commit()

    print(f"\n✓ Executed {rows_inserted} INSERT statements ({errors} errors)")

    # Step 4: Verify tables and counts
    print("\n[4/4] Verifying data...")
    with engine.connect() as conn:
        result = conn.execute(text("""
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'northwind'
            ORDER BY table_name
        """))
        tables = [row[0] for row in result.fetchall()]

        print(f"\n✓ Loaded {len(tables)} tables:\n")

        total_rows = 0
        for table in tables:
            result = conn.execute(text(f"SELECT COUNT(*) FROM northwind.{table}"))
            count = result.scalar()
            total_rows += count
            if count > 0:
                print(f"  ✓ {table}: {count:,} rows")
            else:
                print(f"  - {table}: {count} rows (empty)")

        print(f"\n✅ SUCCESS: {total_rows:,} rows across {len(tables)} tables")

    print("\n" + "=" * 60)

    return {
        'success': True,
        'tables': len(tables),
        'total_rows': total_rows
    }


if __name__ == "__main__":
    load_northwind_to_doltgres()
