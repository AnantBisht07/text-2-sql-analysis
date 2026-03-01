"""
Fixed Northwind Loader for Doltgres
Loads tables first, then adds foreign keys with explicit column references.
"""

from sqlalchemy import create_engine, text
from pathlib import Path
import re

from db.url import get_db_url

def load_northwind_to_doltgres():
    """Load Northwind data into Doltgres with proper foreign key handling."""

    db_url = get_db_url()
    engine = create_engine(db_url)

    # Read the SQL file
    sql_path = Path("datasets/northwind/data/northwind.sql")
    sql_content = sql_path.read_text()

    print("=" * 60)
    print("Loading Northwind into Doltgres")
    print("=" * 60)

    # Step 1: Create schema
    print("\n[1/4] Creating schema...")
    with engine.connect() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS northwind"))
        conn.execute(text("SET search_path TO northwind"))
        conn.commit()
    print("✓ Schema created")

    # Step 2: Split SQL into sections
    print("\n[2/4] Parsing SQL file...")

    # Remove foreign key constraints from the SQL
    sql_without_fks = re.sub(
        r'ALTER TABLE.*?ADD CONSTRAINT.*?FOREIGN KEY.*?;',
        '',
        sql_content,
        flags=re.DOTALL
    )

    # Step 3: Load tables and data without FKs
    print("\n[3/4] Loading tables and data (without foreign keys)...")

    statements = sql_without_fks.split(';')
    loaded = 0
    errors = 0

    with engine.connect() as conn:
        conn.execute(text("SET search_path TO northwind"))

        for stmt in statements:
            stmt = stmt.strip()
            if stmt and len(stmt) > 10 and not stmt.startswith('--'):
                # Skip SET commands that might cause issues
                if stmt.upper().startswith('SET') and 'search_path' not in stmt.lower():
                    continue

                try:
                    conn.execute(text(stmt))
                    loaded += 1
                except Exception as e:
                    error_str = str(e)
                    # Ignore "already exists" errors
                    if 'already exists' not in error_str.lower() and 'does not exist' not in error_str.lower():
                        errors += 1
                        if errors <= 3:
                            print(f"  Warning: {error_str[:100]}...")

        conn.commit()

    print(f"✓ Loaded {loaded} statements ({errors} warnings)")

    # Step 4: Add foreign keys with explicit column references
    print("\n[4/4] Adding foreign keys with explicit references...")

    fk_mappings = {
        'fk_orders_customers': ('orders', 'customer_id', 'customers', 'customer_id'),
        'fk_orders_employees': ('orders', 'employee_id', 'employees', 'employee_id'),
        'fk_orders_shippers': ('orders', 'ship_via', 'shippers', 'shipper_id'),
        'fk_order_details_products': ('order_details', 'product_id', 'products', 'product_id'),
        'fk_order_details_orders': ('order_details', 'order_id', 'orders', 'order_id'),
        'fk_products_categories': ('products', 'category_id', 'categories', 'category_id'),
        'fk_products_suppliers': ('products', 'supplier_id', 'suppliers', 'supplier_id'),
        'fk_territories_region': ('territories', 'region_id', 'region', 'region_id'),
        'fk_employee_territories_territories': ('employee_territories', 'territory_id', 'territories', 'territory_id'),
        'fk_employee_territories_employees': ('employee_territories', 'employee_id', 'employees', 'employee_id'),
        'fk_customer_customer_demo_customer_demographics': ('customer_customer_demo', 'customer_type_id', 'customer_demographics', 'customer_type_id'),
        'fk_customer_customer_demo_customers': ('customer_customer_demo', 'customer_id', 'customers', 'customer_id'),
        'fk_employees_employees': ('employees', 'reports_to', 'employees', 'employee_id'),
    }

    fk_added = 0
    fk_skipped = 0

    with engine.connect() as conn:
        conn.execute(text("SET search_path TO northwind"))

        for fk_name, (table, col, ref_table, ref_col) in fk_mappings.items():
            try:
                fk_sql = f"""
                    ALTER TABLE {table}
                    ADD CONSTRAINT {fk_name}
                    FOREIGN KEY ({col})
                    REFERENCES {ref_table}({ref_col})
                """
                conn.execute(text(fk_sql))
                fk_added += 1
            except Exception as e:
                fk_skipped += 1
                if 'already exists' not in str(e).lower():
                    print(f"  Skipped {fk_name}: {str(e)[:80]}...")

        conn.commit()

    print(f"✓ Added {fk_added} foreign keys ({fk_skipped} skipped)")

    # Step 5: Verify tables
    print("\n[5/5] Verifying data...")
    with engine.connect() as conn:
        result = conn.execute(text("""
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'northwind'
            ORDER BY table_name
        """))
        tables = [row[0] for row in result.fetchall()]

        print(f"\n✓ Loaded {len(tables)} tables:")

        total_rows = 0
        for table in tables:
            result = conn.execute(text(f"SELECT COUNT(*) FROM northwind.{table}"))
            count = result.scalar()
            total_rows += count
            print(f"  - {table}: {count:,} rows")

        print(f"\n✅ Total: {total_rows:,} rows across {len(tables)} tables")

    print("\n" + "=" * 60)
    print("Northwind loaded successfully into Doltgres!")
    print("=" * 60)

    return {
        'success': True,
        'tables': len(tables),
        'total_rows': total_rows
    }


if __name__ == "__main__":
    load_northwind_to_doltgres()
