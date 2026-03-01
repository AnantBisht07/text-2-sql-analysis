"""
Integration Test for Phase 2 - INJECTION Flow

Tests the complete flow:
1. File upload via API endpoint (simulated)
2. Intent detection → INJECTION
3. Schema inference
4. Data loading
5. Schema registry
6. Dolt commit
7. Success response

This test simulates the API call without needing authentication.
"""

import os
import sys
import tempfile
import pandas as pd
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')

from agents.new_sql.orchestrator import new_sql_orchestrator
from agno.utils.log import logger


async def test_injection_flow():
    """Test complete INJECTION flow"""
    print("\n" + "="*80)
    print("INTEGRATION TEST - INJECTION FLOW (Phase 2)")
    print("="*80)

    # ========================================================================
    # TEST 1: Create Test CSV
    # ========================================================================
    print("\n[Test 1] Creating test CSV...")

    test_data = {
        "Customer ID": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
        "Customer Name": [
            "Alice Johnson", "Bob Smith", "Charlie Brown", "David Wilson",
            "Eve Davis", "Frank Miller", "Grace Lee", "Henry Taylor",
            "Ivy Martinez", "Jack Anderson"
        ],
        "Email": [
            "alice@example.com", "bob@example.com", "charlie@example.com",
            "david@example.com", "eve@example.com", "frank@example.com",
            "grace@example.com", "henry@example.com", "ivy@example.com",
            "jack@example.com"
        ],
        "Age": [25, 30, 35, 40, 45, 28, 33, 38, 42, 27],
        "Premium": ["yes", "no", "yes", "no", "yes", "yes", "no", "yes", "no", "yes"],
        "Revenue": [100.50, 200.75, 150.25, 300.00, 250.50, 175.00, 225.75, 275.25, 325.00, 125.50],
        "Country": ["USA", "UK", "Canada", "USA", "UK", "Canada", "USA", "UK", "Canada", "USA"]
    }

    df = pd.DataFrame(test_data)

    # Save to temp file with unique name
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    temp_dir = Path(tempfile.gettempdir()) / "text2sql_test"
    temp_dir.mkdir(exist_ok=True)

    test_filename = f"test_customers_{timestamp}.csv"
    temp_file = temp_dir / test_filename

    df.to_csv(temp_file, index=False)

    print(f"[OK] Test CSV created: {temp_file}")
    print(f"  Rows: {len(df)}, Columns: {len(df.columns)}")

    # ========================================================================
    # TEST 2: Simulate File Upload with INJECTION Message
    # ========================================================================
    print("\n[Test 2] Testing INJECTION flow...")

    # Prepare file_data as it would come from the API
    file_data = {
        "file_path": str(temp_file),
        "filename": test_filename,
        "size_mb": temp_file.stat().st_size / (1024 * 1024),
        "user_id": "test_user_integration"
    }

    # Call orchestrator with INJECTION message
    # The message should trigger INJECTION intent detection
    message = f"Load this customer data from {test_filename}"

    print(f"  Message: {message}")
    print(f"  File: {file_data['filename']}")
    print(f"  Size: {file_data['size_mb']:.2f} MB")

    try:
        response = await new_sql_orchestrator(
            message=message,
            access_token="test-token",  # Dummy token for testing
            session_id="test-session-integration",
            dataset=None,
            file_data=file_data
        )

        print("\n[OK] Orchestrator completed")
        print("\n" + "-"*80)
        print("RESPONSE:")
        print("-"*80)
        print(response)
        print("-"*80)

        # ====================================================================
        # TEST 3: Verify Results
        # ====================================================================
        print("\n[Test 3] Verifying results...")

        # Check if response indicates success
        if "Data Upload Successful" in response or "successfully loaded" in response.lower():
            print("[OK] Success message found in response")

            # Extract table name from response
            if "Table:" in response:
                print("[OK] Table name included in response")

            if "Rows Loaded:" in response or "rows" in response.lower():
                print("[OK] Row count included in response")

            if "DDL Generated:" in response or "CREATE TABLE" in response:
                print("[OK] DDL included in response")

        else:
            print("[FAIL] Response does not indicate success")
            print(f"Response: {response[:500]}")

        # ====================================================================
        # TEST 4: Verify Database
        # ====================================================================
        print("\n[Test 4] Verifying database...")

        import psycopg2

        conn = psycopg2.connect(
            host=os.getenv('DB_HOST', 'localhost'),
            port=int(os.getenv('DB_PORT', 5433)),
            database=os.getenv('DB_DATABASE', 'postgres'),
            user=os.getenv('DB_USER', 'postgres'),
            password=os.getenv('DB_PASS', 'password')
        )
        cursor = conn.cursor()

        # Find the created table
        table_name = f"test_customers_{timestamp}"

        cursor.execute(f"""
            SELECT COUNT(*) FROM public.{table_name}
        """)

        count = cursor.fetchone()[0]

        if count == len(df):
            print(f"[OK] Table public.{table_name} has correct row count: {count}")
        else:
            print(f"[FAIL] Table has {count} rows, expected {len(df)}")

        # Check sample data
        cursor.execute(f"""
            SELECT * FROM public.{table_name} LIMIT 3
        """)

        rows = cursor.fetchall()
        print(f"[OK] Sample data (first 3 rows):")
        for row in rows:
            print(f"  {row}")

        cursor.close()
        conn.close()

        # ====================================================================
        # TEST 5: Verify Schema Registry
        # ====================================================================
        print("\n[Test 5] Verifying schema registry...")

        from agents.new_sql.schema_registry import get_schema_by_name

        schema = await get_schema_by_name("public", table_name)

        if schema:
            print(f"[OK] Schema found in registry:")
            print(f"  Table: {schema['full_table_name']}")
            print(f"  Rows: {schema['row_count']}")
            print(f"  Columns: {schema['column_count']}")
            print(f"  Uploaded by: {schema['uploaded_by']}")
        else:
            print(f"[FAIL] Schema not found in registry")

        # ====================================================================
        # TEST 6: Verify Dolt Commit
        # ====================================================================
        print("\n[Test 6] Verifying Dolt commit...")

        from agents.new_sql.dolt_utils import get_commit_log

        commit_log = await get_commit_log(3)

        if commit_log["status"] == "success" and len(commit_log["commits"]) > 0:
            print(f"[OK] Recent commits:")
            for commit in commit_log["commits"][:3]:
                print(f"  {commit['hash'][:8]}: {commit['message'][:60]}")

            # Check if our table is in recent commits
            latest_commit_msg = commit_log["commits"][0]["message"]
            if table_name in latest_commit_msg:
                print(f"[OK] Latest commit includes our table")
            else:
                print(f"[INFO] Latest commit: {latest_commit_msg}")
        else:
            print(f"[WARNING] Could not verify commits")

        # ====================================================================
        # CLEANUP
        # ====================================================================
        print("\n[Cleanup] Removing test data...")

        try:
            # Drop table
            conn = psycopg2.connect(
                host=os.getenv('DB_HOST', 'localhost'),
                port=int(os.getenv('DB_PORT', 5433)),
                database=os.getenv('DB_DATABASE', 'postgres'),
                user=os.getenv('DB_USER', 'postgres'),
                password=os.getenv('DB_PASS', 'password')
            )
            cursor = conn.cursor()

            cursor.execute(f"DROP TABLE IF EXISTS public.{table_name}")
            conn.commit()

            # Commit the deletion
            cursor.execute(f"SELECT DOLT_ADD('public.{table_name}')")
            cursor.execute("SELECT DOLT_COMMIT('-m', 'Cleanup: removed integration test table')")
            conn.commit()

            cursor.close()
            conn.close()

            print("[OK] Test table dropped")

        except Exception as e:
            print(f"[WARNING] Could not clean up table: {e}")

        try:
            # Delete test CSV
            temp_file.unlink()
            print("[OK] Test CSV deleted")
        except:
            pass

        try:
            # Delete from registry
            conn = psycopg2.connect(
                host=os.getenv('DB_HOST', 'localhost'),
                port=int(os.getenv('DB_PORT', 5433)),
                database=os.getenv('DB_DATABASE', 'postgres'),
                user=os.getenv('DB_USER', 'postgres'),
                password=os.getenv('DB_PASS', 'password')
            )
            cursor = conn.cursor()

            cursor.execute("""
                DELETE FROM ai.schema_registry
                WHERE table_name = %s
            """, (table_name,))

            conn.commit()
            cursor.close()
            conn.close()

            print("[OK] Registry entry deleted")

        except Exception as e:
            print(f"[WARNING] Could not clean up registry: {e}")

    except Exception as e:
        print(f"\n[FAIL] Integration test failed: {e}")
        import traceback
        traceback.print_exc()

        # Clean up on error
        if temp_file.exists():
            temp_file.unlink()

    print("\n" + "="*80)
    print("INTEGRATION TEST COMPLETE")
    print("="*80 + "\n")


if __name__ == "__main__":
    """Run integration test"""
    import asyncio

    asyncio.run(test_injection_flow())
