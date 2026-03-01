"""
Phase 1: Analyze Current Database Structure
Scans PostgreSQL for tables with vector columns and generates migration inventory
"""

import psycopg2
import json
from datetime import datetime

# Database connection
PG_CONFIG = {
    "host": "localhost",
    "port": 5434,
    "user": "ai",
    "password": "ai",
    "database": "ai"
}

def analyze_database():
    """Analyze PostgreSQL database for vector columns and generate migration plan"""

    print("=" * 60)
    print("Phase 1: Analyzing Current Database Structure")
    print("=" * 60)
    print()

    conn = psycopg2.connect(**PG_CONFIG)
    cursor = conn.cursor()

    # Find all tables with vector columns
    print("📊 Scanning for tables with vector columns...")
    cursor.execute("""
        SELECT
            table_schema,
            table_name,
            column_name,
            udt_name
        FROM information_schema.columns
        WHERE data_type = 'USER-DEFINED'
          AND udt_name = 'vector'
        ORDER BY table_schema, table_name;
    """)

    vector_tables = cursor.fetchall()

    # Get all tables without vectors
    print("📊 Scanning for tables without vector columns...")
    cursor.execute("""
        SELECT DISTINCT
            t.table_schema,
            t.table_name
        FROM information_schema.tables t
        WHERE t.table_schema NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
          AND t.table_type = 'BASE TABLE'
          AND NOT EXISTS (
              SELECT 1
              FROM information_schema.columns c
              WHERE c.table_schema = t.table_schema
                AND c.table_name = t.table_name
                AND c.data_type = 'USER-DEFINED'
                AND c.udt_name = 'vector'
          )
        ORDER BY t.table_schema, t.table_name;
    """)

    non_vector_tables = cursor.fetchall()

    # Get row counts for all tables
    print("📊 Counting rows in all tables...")

    migration_inventory = {
        "analysis_date": datetime.now().isoformat(),
        "tables_with_vectors": [],
        "tables_without_vectors": [],
        "summary": {
            "total_tables": 0,
            "tables_with_vectors": 0,
            "tables_without_vectors": 0,
            "total_rows": 0
        }
    }

    # Process tables with vectors
    print("\n" + "=" * 60)
    print("📋 Tables WITH Vector Columns (Need Splitting)")
    print("=" * 60)

    for schema, table, column, udt in vector_tables:
        # Get row count
        cursor.execute(f'SELECT COUNT(*) FROM "{schema}"."{table}"')
        row_count = cursor.fetchone()[0]

        # Get vector dimension
        cursor.execute(f'''
            SELECT vector_dims(CAST(NULL AS vector))
            FROM "{schema}"."{table}"
            LIMIT 1
        ''')
        try:
            vector_dim = cursor.fetchone()[0] if cursor.rowcount > 0 else 1536
        except:
            vector_dim = 1536  # Default OpenAI embedding size

        table_info = {
            "schema": schema,
            "table": table,
            "vector_column": column,
            "vector_dimension": vector_dim,
            "row_count": row_count,
            "migration_strategy": "split_and_migrate",
            "target_doltgres_table": f"{schema}.{table}",
            "target_qdrant_collection": f"{table}_vectors"
        }

        migration_inventory["tables_with_vectors"].append(table_info)
        migration_inventory["summary"]["tables_with_vectors"] += 1
        migration_inventory["summary"]["total_rows"] += row_count

        print(f"\n✅ {schema}.{table}")
        print(f"   Vector Column: {column} (dimension: {vector_dim})")
        print(f"   Rows: {row_count:,}")
        print(f"   → Doltgres: {schema}.{table} (without {column})")
        print(f"   → Qdrant: {table}_vectors collection")

    # Process tables without vectors
    print("\n" + "=" * 60)
    print("📋 Tables WITHOUT Vector Columns (Direct Migration)")
    print("=" * 60)

    for schema, table in non_vector_tables:
        # Get row count
        cursor.execute(f'SELECT COUNT(*) FROM "{schema}"."{table}"')
        row_count = cursor.fetchone()[0]

        table_info = {
            "schema": schema,
            "table": table,
            "row_count": row_count,
            "migration_strategy": "direct_migrate_to_doltgres",
            "target_doltgres_table": f"{schema}.{table}"
        }

        migration_inventory["tables_without_vectors"].append(table_info)
        migration_inventory["summary"]["tables_without_vectors"] += 1
        migration_inventory["summary"]["total_rows"] += row_count

        print(f"\n✅ {schema}.{table}")
        print(f"   Rows: {row_count:,}")
        print(f"   → Doltgres: {schema}.{table} (direct copy)")

    migration_inventory["summary"]["total_tables"] = (
        migration_inventory["summary"]["tables_with_vectors"] +
        migration_inventory["summary"]["tables_without_vectors"]
    )

    # Print summary
    print("\n" + "=" * 60)
    print("📊 Migration Summary")
    print("=" * 60)
    print(f"\nTotal Tables: {migration_inventory['summary']['total_tables']}")
    print(f"  • With Vectors: {migration_inventory['summary']['tables_with_vectors']} tables")
    print(f"  • Without Vectors: {migration_inventory['summary']['tables_without_vectors']} tables")
    print(f"\nTotal Rows: {migration_inventory['summary']['total_rows']:,}")

    # Estimate migration time
    vector_tables_count = migration_inventory['summary']['tables_with_vectors']
    estimated_hours = 2 + (vector_tables_count * 0.5)  # Base 2 hours + 30min per vector table

    print(f"\nEstimated Migration Time: {estimated_hours:.1f} hours")

    # Save inventory to file
    output_file = "migration_inventory.json"
    with open(output_file, "w") as f:
        json.dump(migration_inventory, f, indent=2)

    print(f"\n✅ Migration inventory saved to: {output_file}")

    cursor.close()
    conn.close()

    return migration_inventory

def print_next_steps(inventory):
    """Print next steps based on analysis"""
    print("\n" + "=" * 60)
    print("🎯 Next Steps")
    print("=" * 60)

    print("\n1. Review migration_inventory.json")
    print("2. Backup your PostgreSQL database:")
    print("   docker exec text-2-sql_openanalyst-main-pgvector-1 pg_dump -U ai ai > backup_$(date +%Y%m%d).sql")

    print("\n3. Run Phase 2: Export vectors to Qdrant")
    print("   python scripts/migration/export_vectors_to_qdrant.py")

    print("\n4. Run Phase 3: Export relational data to Doltgres")
    print("   python scripts/migration/export_to_doltgres.py")

    print("\n5. Test the migration:")
    print("   python tests/test_migration_integrity.py")

if __name__ == "__main__":
    try:
        inventory = analyze_database()
        print_next_steps(inventory)

        print("\n" + "=" * 60)
        print("✅ Phase 1 Complete!")
        print("=" * 60)

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
