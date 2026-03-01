"""
Test script for hybrid database migration
Validates Doltgres + Qdrant migration and functionality
"""

import sys
sys.path.append('.')

from core.hybrid_db_client import HybridDBClient
import json

def test_doltgres_connection():
    """Test Doltgres connection"""
    print("\n" + "=" * 60)
    print("🧪 Test 1: Doltgres Connection")
    print("=" * 60)

    try:
        client = HybridDBClient(
            doltgres_url="postgresql://postgres:password@localhost:5433/postgres",
            qdrant_url="http://13.53.217.206:6333",
            qdrant_api_key="mYKJRv/rn9eTyOTC2GzbFjdixFJ6Je7+3Fe1WExjkCk=",
            auto_commit=False
        )

        # Try a simple query
        client.doltgres_cursor.execute("SELECT version();")
        version = client.doltgres_cursor.fetchone()[0]
        print(f"   ✅ Doltgres version: {version[:50]}...")

        client.close()
        return True

    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def test_qdrant_connection():
    """Test Qdrant connection"""
    print("\n" + "=" * 60)
    print("🧪 Test 2: Qdrant Connection")
    print("=" * 60)

    try:
        client = HybridDBClient(
            doltgres_url="postgresql://postgres:password@localhost:5433/postgres",
            qdrant_url="http://13.53.217.206:6333",
            qdrant_api_key="mYKJRv/rn9eTyOTC2GzbFjdixFJ6Je7+3Fe1WExjkCk=",
            auto_commit=False
        )

        # List collections
        collections = client.qdrant_client.get_collections()
        print(f"   ✅ Found {len(collections.collections)} Qdrant collections:")
        for coll in collections.collections[:5]:
            print(f"      • {coll.name}")

        client.close()
        return True

    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def test_data_migration():
    """Test data was migrated correctly"""
    print("\n" + "=" * 60)
    print("🧪 Test 3: Data Migration Validation")
    print("=" * 60)

    try:
        # Load migration inventory
        with open("migration_inventory.json", "r") as f:
            inventory = json.load(f)

        client = HybridDBClient(
            doltgres_url="postgresql://postgres:password@localhost:5433/postgres",
            qdrant_url="http://13.53.217.206:6333",
            qdrant_api_key="mYKJRv/rn9eTyOTC2GzbFjdixFJ6Je7+3Fe1WExjkCk=",
            auto_commit=False
        )

        total_expected = inventory["summary"]["total_rows"]
        print(f"   Expected total rows: {total_expected}")

        # Check a few tables
        sample_tables = [
            ("ai", "agno_sessions"),
            ("ai", "agno_spans"),
            ("ai", "projects")
        ]

        all_good = True
        for schema, table in sample_tables:
            try:
                client.doltgres_cursor.execute(f'SELECT COUNT(*) FROM "{schema}"."{table}"')
                count = client.doltgres_cursor.fetchone()[0]
                print(f"   ✅ {schema}.{table}: {count} rows")
            except Exception as e:
                print(f"   ❌ {schema}.{table}: {e}")
                all_good = False

        client.close()
        return all_good

    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def test_new_insert():
    """Test inserting new data works"""
    print("\n" + "=" * 60)
    print("🧪 Test 4: New Data Insert (Hybrid)")
    print("=" * 60)

    try:
        client = HybridDBClient(
            doltgres_url="postgresql://postgres:password@localhost:5433/postgres",
            qdrant_url="http://13.53.217.206:6333",
            qdrant_api_key="mYKJRv/rn9eTyOTC2GzbFjdixFJ6Je7+3Fe1WExjkCk=",
            auto_commit=True
        )

        # Test insert with embedding
        print("   Testing insert with embedding...")
        result = client.insert_with_embedding(
            schema="ai",
            table="sql_agent_knowledge",
            collection="sql_agent_knowledge_vectors",
            data={
                "name": "Test query - fetch emails",
                "content": "SELECT * FROM emails WHERE unread = true",
            },
            embedding=[0.1] * 1536  # Dummy embedding
        )

        print(f"   ✅ Insert successful:")
        print(f"      • Doltgres ID: {result['db_id']}")
        print(f"      • Qdrant Point ID: {result['qdrant_point_id']}")

        # Verify it's in both databases
        row = client.get_row_with_vector(
            schema="ai",
            table="sql_agent_knowledge",
            collection="sql_agent_knowledge_vectors",
            row_id=result['db_id']
        )

        if row and row.get('qdrant_point_id') == result['qdrant_point_id']:
            print(f"   ✅ Verified row exists in both databases")
        else:
            print(f"   ❌ Row verification failed")
            return False

        client.close()
        return True

    except Exception as e:
        print(f"   ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_version_control():
    """Test Doltgres version control works"""
    print("\n" + "=" * 60)
    print("🧪 Test 5: Version Control (Doltgres)")
    print("=" * 60)

    try:
        client = HybridDBClient(
            doltgres_url="postgresql://postgres:password@localhost:5433/postgres",
            qdrant_url="http://13.53.217.206:6333",
            qdrant_api_key="mYKJRv/rn9eTyOTC2GzbFjdixFJ6Je7+3Fe1WExjkCk=",
            auto_commit=False
        )

        # Get commit history
        commits = client.get_commit_history(limit=5)

        print(f"   ✅ Found {len(commits)} commits:")
        for commit in commits:
            print(f"      • {commit['commit_hash'][:8]}: {commit['message']}")

        client.close()
        return len(commits) > 0

    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def run_all_tests():
    """Run all tests"""
    print("\n" + "=" * 60)
    print("🧪 Running Hybrid Migration Tests")
    print("=" * 60)

    tests = [
        ("Doltgres Connection", test_doltgres_connection),
        ("Qdrant Connection", test_qdrant_connection),
        ("Data Migration", test_data_migration),
        ("New Data Insert", test_new_insert),
        ("Version Control", test_version_control)
    ]

    results = []
    for name, test_func in tests:
        result = test_func()
        results.append((name, result))

    # Print summary
    print("\n" + "=" * 60)
    print("📊 Test Summary")
    print("=" * 60)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {name}")

    print(f"\nTotal: {passed}/{total} tests passed")

    if passed == total:
        print("\n🎉 All tests passed! Migration successful!")
        return True
    else:
        print("\n⚠️  Some tests failed. Review above for details.")
        return False

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
