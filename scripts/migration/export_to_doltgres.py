"""
Phase 3: Export Relational Data from PostgreSQL to Doltgres
Exports all tables (without vector columns) to Doltgres with version control
"""

import psycopg2
import json
import subprocess
from datetime import datetime
import os

# Configuration
PG_CONFIG = {
    "host": "localhost",
    "port": 5434,
    "user": "ai",
    "password": "ai",
    "database": "ai"
}

DOLTGRES_CONFIG = {
    "host": "localhost",
    "port": 5433,
    "user": "postgres",
    "password": "password",
    "database": "postgres"
}

def export_schema_without_vectors(schema, exclude_vector_columns=True):
    """Export a schema from PostgreSQL, optionally excluding vector columns"""

    print(f"\n📤 Exporting schema: {schema}")

    # Create dumps directory if not exists
    os.makedirs("dumps", exist_ok=True)

    dump_file = f"dumps/{schema}_no_vectors.sql"

    # Build pg_dump command
    pg_container = "text-2-sql_openanalyst-main-pgvector-1"

    cmd = [
        "docker", "exec", pg_container,
        "pg_dump",
        "-U", PG_CONFIG["user"],
        "-d", PG_CONFIG["database"],
        "--schema", schema,
        "--no-owner",
        "--no-acl",
        "--clean"  # Drop existing objects before creating
    ]

    print(f"   Running: {' '.join(cmd)}")

    try:
        # Run pg_dump with UTF-8 encoding (fixes Windows encoding issues)
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',  # Replace undecodable bytes instead of crashing
            check=True
        )

        sql_dump = result.stdout

        if not sql_dump:
            print(f"   ⚠️  Empty dump received, trying alternative method...")
            # Alternative: pipe directly to file
            with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
                stdout, stderr = proc.communicate()
                sql_dump = stdout.decode('utf-8', errors='replace')

        # If exclude_vector_columns, remove vector column definitions
        if exclude_vector_columns and sql_dump:
            print(f"   🔧 Removing vector columns from dump...")
            sql_dump = remove_vector_columns_from_dump(sql_dump)

        # Write to file
        with open(dump_file, "w", encoding="utf-8") as f:
            f.write(sql_dump or "")

        print(f"   ✅ Exported to: {dump_file}")
        return dump_file

    except subprocess.CalledProcessError as e:
        print(f"   ❌ Error: {e.stderr}")
        raise

def remove_vector_columns_from_dump(sql_dump):
    """Remove vector column definitions from SQL dump"""

    lines = sql_dump.split('\n')
    cleaned_lines = []

    for line in lines:
        # Skip lines that define vector columns
        if 'vector(' in line.lower() and 'embedding' in line.lower():
            print(f"      Removing: {line.strip()[:80]}...")
            continue
        cleaned_lines.append(line)

    return '\n'.join(cleaned_lines)

def import_to_doltgres(dump_file):
    """Import SQL dump to Doltgres"""

    print(f"\n📥 Importing to Doltgres: {dump_file}")

    # Copy dump file to Doltgres container
    print("   Copying dump file to container...")
    subprocess.run([
        "docker", "cp",
        dump_file,
        "doltgres-test:/tmp/"
    ], check=True)

    dump_filename = os.path.basename(dump_file)

    # Import to Doltgres
    print("   Importing SQL dump...")
    result = subprocess.run([
        "docker", "exec",
        "-e", f"PGPASSWORD={DOLTGRES_CONFIG['password']}",
        "doltgres-test",
        "psql",
        "-h", "127.0.0.1",
        "-U", DOLTGRES_CONFIG["user"],
        "-d", DOLTGRES_CONFIG["database"],
        "-f", f"/tmp/{dump_filename}"
    ], capture_output=True, text=True)

    if result.returncode != 0:
        print(f"   ⚠️  Import had errors (may be okay):")
        print(result.stderr[:500])  # Show first 500 chars
    else:
        print(f"   ✅ Import successful")

    return result.returncode == 0

def add_qdrant_point_id_columns():
    """Add qdrant_point_id columns to tables that had vectors"""

    print("\n🔧 Adding qdrant_point_id columns to migrated tables...")

    # Load migration inventory
    with open("migration_inventory.json", "r") as f:
        inventory = json.load(f)

    conn = psycopg2.connect(
        host=DOLTGRES_CONFIG["host"],
        port=DOLTGRES_CONFIG["port"],
        user=DOLTGRES_CONFIG["user"],
        password=DOLTGRES_CONFIG["password"],
        database=DOLTGRES_CONFIG["database"]
    )
    cursor = conn.cursor()

    for table_info in inventory["tables_with_vectors"]:
        schema = table_info["schema"]
        table = table_info["table"]

        try:
            # Add qdrant_point_id column
            alter_sql = f'''
                ALTER TABLE "{schema}"."{table}"
                ADD COLUMN IF NOT EXISTS qdrant_point_id TEXT;
            '''
            cursor.execute(alter_sql)
            conn.commit()

            print(f"   ✅ Added qdrant_point_id to {schema}.{table}")

            # Load vector mapping if exists
            mapping_file = f"vector_mapping_{schema}_{table}.json"
            if os.path.exists(mapping_file):
                with open(mapping_file, "r") as f:
                    mapping = json.load(f)

                # Update rows with qdrant_point_id
                for db_id, point_id in mapping.items():
                    update_sql = f'''
                        UPDATE "{schema}"."{table}"
                        SET qdrant_point_id = %s
                        WHERE id = %s
                    '''
                    cursor.execute(update_sql, (point_id, int(db_id)))

                conn.commit()
                print(f"      Updated {len(mapping)} rows with qdrant_point_id")

        except Exception as e:
            print(f"   ⚠️  Error for {schema}.{table}: {e}")

    cursor.close()
    conn.close()

def create_doltgres_commit(message):
    """Create a Doltgres version control commit"""

    print(f"\n📝 Creating Doltgres commit...")

    # Add all tables
    subprocess.run([
        "docker", "exec",
        "-e", f"PGPASSWORD={DOLTGRES_CONFIG['password']}",
        "doltgres-test",
        "psql",
        "-h", "127.0.0.1",
        "-U", DOLTGRES_CONFIG["user"],
        "-d", DOLTGRES_CONFIG["database"],
        "-c", "SELECT DOLT_ADD('-A');"
    ], check=True)

    # Create commit
    result = subprocess.run([
        "docker", "exec",
        "-e", f"PGPASSWORD={DOLTGRES_CONFIG['password']}",
        "doltgres-test",
        "psql",
        "-h", "127.0.0.1",
        "-U", DOLTGRES_CONFIG["user"],
        "-d", DOLTGRES_CONFIG["database"],
        "-c", f"SELECT DOLT_COMMIT('-m', '{message}');"
    ], capture_output=True, text=True)

    if result.returncode == 0:
        print(f"   ✅ Commit created: {message}")
    else:
        print(f"   ⚠️  Commit failed: {result.stderr}")

def verify_migration():
    """Verify all tables were migrated correctly"""

    print("\n" + "=" * 60)
    print("🔍 Verifying Doltgres Migration")
    print("=" * 60)

    # Load migration inventory
    with open("migration_inventory.json", "r") as f:
        inventory = json.load(f)

    # Connect to PostgreSQL
    pg_conn = psycopg2.connect(**PG_CONFIG)
    pg_cursor = pg_conn.cursor()

    # Connect to Doltgres
    dolt_conn = psycopg2.connect(
        host=DOLTGRES_CONFIG["host"],
        port=DOLTGRES_CONFIG["port"],
        user=DOLTGRES_CONFIG["user"],
        password=DOLTGRES_CONFIG["password"],
        database=DOLTGRES_CONFIG["database"]
    )
    dolt_cursor = dolt_conn.cursor()

    all_good = True

    # Check all tables
    all_tables = inventory["tables_with_vectors"] + inventory["tables_without_vectors"]

    for table_info in all_tables:
        schema = table_info["schema"]
        table = table_info["table"]
        expected_count = table_info["row_count"]

        try:
            # Get count in Doltgres
            dolt_cursor.execute(f'SELECT COUNT(*) FROM "{schema}"."{table}"')
            actual_count = dolt_cursor.fetchone()[0]

            status = "✅" if actual_count == expected_count else "⚠️"
            print(f"\n{status} {schema}.{table}")
            print(f"   Expected: {expected_count} rows")
            print(f"   Actual: {actual_count} rows")

            if actual_count != expected_count:
                all_good = False

        except Exception as e:
            print(f"\n❌ {schema}.{table}")
            print(f"   Error: {str(e)}")
            all_good = False

    pg_cursor.close()
    pg_conn.close()
    dolt_cursor.close()
    dolt_conn.close()

    if all_good:
        print("\n✅ All tables migrated successfully!")
    else:
        print("\n⚠️  Some mismatches detected. Review above.")

    return all_good

def export_to_doltgres():
    """Main function to export all data to Doltgres"""

    print("=" * 60)
    print("Phase 3: Exporting Relational Data to Doltgres")
    print("=" * 60)
    print()

    # Load migration inventory
    with open("migration_inventory.json", "r") as f:
        inventory = json.load(f)

    # Get unique schemas
    schemas = set()
    for table_info in inventory["tables_with_vectors"] + inventory["tables_without_vectors"]:
        schemas.add(table_info["schema"])

    print(f"📋 Found {len(schemas)} schema(s) to migrate: {', '.join(schemas)}")

    # Export each schema
    exported_files = []
    for schema in schemas:
        dump_file = export_schema_without_vectors(schema, exclude_vector_columns=True)
        exported_files.append(dump_file)

    # Import to Doltgres
    print("\n" + "=" * 60)
    print("📥 Importing to Doltgres")
    print("=" * 60)

    for dump_file in exported_files:
        import_to_doltgres(dump_file)

    # Add qdrant_point_id columns
    add_qdrant_point_id_columns()

    # Create initial commit
    create_doltgres_commit("Initial migration from PostgreSQL (hybrid architecture)")

    # Verify migration
    verify_migration()

    print("\n" + "=" * 60)
    print("✅ Phase 3 Complete!")
    print("=" * 60)

if __name__ == "__main__":
    try:
        export_to_doltgres()

        print("\n🎯 Next Steps:")
        print("   1. Review Doltgres data: docker exec -it doltgres-test psql -h 127.0.0.1 -U postgres -d postgres")
        print("   2. View commit history: SELECT * FROM dolt_log;")
        print("   3. Create HybridDBClient for new uploads")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
