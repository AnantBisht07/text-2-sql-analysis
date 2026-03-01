"""
Phase 2: Export Vectors from PostgreSQL to Qdrant
Extracts all vector embeddings from pgvector and uploads to Qdrant collections
"""

import psycopg2
import json
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct
import uuid
from datetime import datetime

# Configuration
PG_CONFIG = {
    "host": "localhost",
    "port": 5434,
    "user": "ai",
    "password": "ai",
    "database": "ai"
}

QDRANT_URL = "http://13.53.217.206:6333"
QDRANT_API_KEY = "mYKJRv/rn9eTyOTC2GzbFjdixFJ6Je7+3Fe1WExjkCk="

def export_vectors_to_qdrant():
    """Export all vectors from PostgreSQL to Qdrant"""

    print("=" * 60)
    print("Phase 2: Exporting Vectors to Qdrant")
    print("=" * 60)
    print()

    # Load migration inventory
    with open("migration_inventory.json", "r") as f:
        inventory = json.load(f)

    # Connect to PostgreSQL
    pg_conn = psycopg2.connect(**PG_CONFIG)
    pg_cursor = pg_conn.cursor()

    # Connect to Qdrant
    qdrant_client = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)

    migration_results = {
        "migration_date": datetime.now().isoformat(),
        "tables_migrated": [],
        "total_vectors_migrated": 0,
        "errors": []
    }

    # Process each table with vectors
    for table_info in inventory["tables_with_vectors"]:
        schema = table_info["schema"]
        table = table_info["table"]
        vector_col = table_info["vector_column"]
        collection_name = table_info["target_qdrant_collection"]

        print(f"\n📤 Exporting vectors from {schema}.{table}...")
        print(f"   Target collection: {collection_name}")

        try:
            # Get all rows with embeddings
            query = f'''
                SELECT id, {vector_col}, *
                FROM "{schema}"."{table}"
                WHERE {vector_col} IS NOT NULL
            '''
            pg_cursor.execute(query)
            rows = pg_cursor.fetchall()

            if len(rows) == 0:
                print(f"   ⚠️  No vectors found (table is empty)")
                migration_results["tables_migrated"].append({
                    "table": f"{schema}.{table}",
                    "collection": collection_name,
                    "vectors_migrated": 0,
                    "status": "success_empty"
                })
                continue

            # Get column names
            col_names = [desc[0] for desc in pg_cursor.description]

            # Prepare points for Qdrant
            points = []
            vector_mapping = {}  # Map db_id to qdrant_point_id

            for row in rows:
                row_dict = dict(zip(col_names, row))
                db_id = row_dict['id']
                vector = row_dict[vector_col]

                # Generate unique point ID
                point_id = str(uuid.uuid4())

                # Extract metadata (all columns except the vector)
                payload = {k: v for k, v in row_dict.items() if k != vector_col}
                payload['db_id'] = db_id  # Keep reference to original DB ID

                # Create point
                point = PointStruct(
                    id=point_id,
                    vector=vector,
                    payload=payload
                )
                points.append(point)
                vector_mapping[db_id] = point_id

            # Upload to Qdrant
            print(f"   📤 Uploading {len(points)} vectors to Qdrant...")
            qdrant_client.upsert(
                collection_name=collection_name,
                points=points
            )

            # Save mapping for later (to link Doltgres records to Qdrant points)
            mapping_file = f"vector_mapping_{schema}_{table}.json"
            with open(mapping_file, "w") as f:
                json.dump(vector_mapping, f, indent=2)

            print(f"   ✅ {len(points)} vectors uploaded successfully")
            print(f"   📝 Mapping saved to: {mapping_file}")

            migration_results["tables_migrated"].append({
                "table": f"{schema}.{table}",
                "collection": collection_name,
                "vectors_migrated": len(points),
                "status": "success",
                "mapping_file": mapping_file
            })
            migration_results["total_vectors_migrated"] += len(points)

        except Exception as e:
            error_msg = f"Error migrating {schema}.{table}: {str(e)}"
            print(f"   ❌ {error_msg}")
            migration_results["errors"].append(error_msg)
            import traceback
            traceback.print_exc()

    # Save migration results
    results_file = "vector_migration_results.json"
    with open(results_file, "w") as f:
        json.dump(migration_results, f, indent=2)

    # Print summary
    print("\n" + "=" * 60)
    print("📊 Vector Migration Summary")
    print("=" * 60)
    print(f"\nTables Processed: {len(migration_results['tables_migrated'])}")
    print(f"Total Vectors Migrated: {migration_results['total_vectors_migrated']}")
    print(f"Errors: {len(migration_results['errors'])}")

    if migration_results['errors']:
        print("\n⚠️  Errors encountered:")
        for error in migration_results['errors']:
            print(f"   • {error}")

    print(f"\n✅ Results saved to: {results_file}")

    pg_cursor.close()
    pg_conn.close()

    return migration_results

def verify_migration():
    """Verify vectors were uploaded correctly"""
    print("\n" + "=" * 60)
    print("🔍 Verifying Vector Migration")
    print("=" * 60)

    qdrant_client = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)

    # Load migration inventory
    with open("migration_inventory.json", "r") as f:
        inventory = json.load(f)

    all_good = True

    for table_info in inventory["tables_with_vectors"]:
        collection_name = table_info["target_qdrant_collection"]
        expected_count = table_info["row_count"]

        try:
            # Get collection info
            collection_info = qdrant_client.get_collection(collection_name)
            actual_count = collection_info.points_count

            status = "✅" if actual_count == expected_count else "⚠️"
            print(f"\n{status} {collection_name}")
            print(f"   Expected: {expected_count} vectors")
            print(f"   Actual: {actual_count} vectors")

            if actual_count != expected_count:
                all_good = False

        except Exception as e:
            print(f"\n❌ {collection_name}")
            print(f"   Error: {str(e)}")
            all_good = False

    if all_good:
        print("\n✅ All vectors migrated successfully!")
    else:
        print("\n⚠️  Some mismatches detected. Review above.")

    return all_good

if __name__ == "__main__":
    try:
        print("\n🚀 Starting Phase 2: Vector Migration\n")

        results = export_vectors_to_qdrant()

        print("\n" + "=" * 60)

        if results["total_vectors_migrated"] > 0:
            verify_migration()
        else:
            print("\n✅ No vectors to migrate (all tables empty)")

        print("\n" + "=" * 60)
        print("✅ Phase 2 Complete!")
        print("=" * 60)

        print("\n🎯 Next Step:")
        print("   python scripts/migration/export_to_doltgres.py")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
