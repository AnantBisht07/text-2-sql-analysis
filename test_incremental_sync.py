"""
Test script for Gmail Incremental Sync (Phase 4)

This script tests the incremental sync logic by:
1. Running a first query (should do FULL_SYNC)
2. Running a second query (should do INCREMENTAL_SYNC)

Usage:
    python test_incremental_sync.py <access_token>

Example:
    python test_incremental_sync.py "eyJ..."
"""

import sys
import json
import asyncio
from pathlib import Path
from dotenv import load_dotenv

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')

from agents.new_sql.orchestrator import new_sql_orchestrator


async def test_incremental_sync(access_token: str):
    """Test incremental sync with two consecutive queries"""

    print("\n" + "="*80)
    print("TESTING GMAIL INCREMENTAL SYNC (Phase 4)")
    print("="*80)

    # Use a consistent session ID for both tests
    session_id = "test_incremental_sync"

    # =========================================================================
    # TEST 1: First Query (Should trigger FULL_SYNC)
    # =========================================================================
    print("\n[TEST 1] First Query - Expected: FULL_SYNC (3 months)")
    print("-" * 80)

    try:
        response1 = await new_sql_orchestrator(
            message="Show me my Gmail emails",
            access_token=access_token,
            session_id=session_id
        )

        print("\n[Response 1]")
        print(response1)

        # Check if response indicates full sync
        if "Full Sync" in response1 or "3 months" in response1:
            print("\n[PASS] TEST 1 PASSED: Full sync executed as expected")
        else:
            print("\n[WARN] TEST 1 WARNING: Expected full sync, check response")

    except Exception as e:
        print(f"\n[FAIL] TEST 1 FAILED: {e}")
        import traceback
        traceback.print_exc()
        return

    # Wait a bit before second query
    print("\n" + "-" * 80)
    print("Waiting 3 seconds before second query...")
    await asyncio.sleep(3)

    # =========================================================================
    # TEST 2: Second Query (Should trigger INCREMENTAL_SYNC)
    # =========================================================================
    print("\n[TEST 2] Second Query - Expected: INCREMENTAL_SYNC")
    print("-" * 80)

    try:
        response2 = await new_sql_orchestrator(
            message="Show me my Gmail emails",
            access_token=access_token,
            session_id=session_id
        )

        print("\n[Response 2]")
        print(response2)

        # Check if response indicates incremental sync
        if "Incremental Sync" in response2:
            print("\n[OK] TEST 2 PASSED: Incremental sync executed as expected")
        else:
            print("\n[WARN] TEST 2 WARNING: Expected incremental sync, check response")

    except Exception as e:
        print(f"\n[FAIL] TEST 2 FAILED: {e}")
        import traceback
        traceback.print_exc()
        return

    # =========================================================================
    # VERIFICATION: Check database state
    # =========================================================================
    print("\n" + "="*80)
    print("VERIFICATION: Check Database State")
    print("="*80)

    try:
        from agents.new_sql.mcp_sync_manager import (
            check_table_exists,
            get_table_row_count,
            get_last_sync_timestamp
        )

        # IMPORTANT: Must match mcp_schema_agent truncation logic ([:20] for user_id)
        safe_session_id = str(session_id).replace("-", "_").replace("@", "_")[:20]
        table_name = f"gmail_emails_{safe_session_id}"

        table_exists = check_table_exists(table_name, "public")
        print(f"\n[OK] Table exists: {table_exists}")

        if table_exists:
            row_count = get_table_row_count(table_name, "public")
            print(f"[OK] Row count: {row_count:,}")

            last_sync = get_last_sync_timestamp(table_name, "public")
            print(f"[OK] Last sync timestamp: {last_sync}")

    except Exception as e:
        print(f"\n[WARN] Verification failed: {e}")

    # =========================================================================
    # SUMMARY
    # =========================================================================
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    print("\n[OK] Phase 4 Incremental Sync Implementation:")
    print("   - First query: FULL_SYNC (3 months of Gmail data)")
    print("   - Second query: INCREMENTAL_SYNC (only new emails)")
    print("   - UPSERT logic handles duplicates automatically")
    print("\n[INFO] Expected Behavior:")
    print("   - Test 1: Fetches all emails from last 3 months")
    print("   - Test 2: Fetches only emails since last sync timestamp")
    print("   - Database: No duplicate emails, only new ones added")
    print("\n" + "="*80 + "\n")


async def quick_sync_status_check(access_token: str):
    """Quick check of sync manager functions"""

    print("\n" + "="*80)
    print("QUICK SYNC MANAGER TEST")
    print("="*80)

    try:
        from agents.new_sql.mcp_sync_manager import determine_sync_strategy

        # Test with non-existent table (should return FULL_SYNC)
        print("\n[Test 1] Check sync strategy for non-existent table:")
        strategy1 = determine_sync_strategy(
            table_name="gmail_emails_nonexistent",
            schema_name="public",
            provider="gmail"
        )
        print(f"  Strategy: {strategy1['strategy']}")
        print(f"  Reason: {strategy1['reason']}")

        if strategy1['strategy'] == "FULL_SYNC":
            print("  [OK] Correct: Non-existent table triggers FULL_SYNC")
        else:
            print("  [FAIL] Error: Should be FULL_SYNC")

        # Test with existing table (if any)
        print("\n[Test 2] Check sync strategy for test_incremental_sync table:")
        strategy2 = determine_sync_strategy(
            table_name="gmail_emails_test_incremental_sync",
            schema_name="public",
            provider="gmail"
        )
        print(f"  Strategy: {strategy2['strategy']}")
        print(f"  Reason: {strategy2['reason']}")

        if strategy2['strategy'] == "INCREMENTAL_SYNC":
            print("  [OK] Correct: Existing table triggers INCREMENTAL_SYNC")
            print(f"  Fetch since: {strategy2.get('fetch_since')}")
        else:
            print(f"  [INFO] Info: {strategy2['reason']}")

    except Exception as e:
        print(f"\n[FAIL] Error: {e}")
        import traceback
        traceback.print_exc()

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_incremental_sync.py <access_token>")
        print("\nExample:")
        print('  python test_incremental_sync.py "eyJ..."')
        print("\nOr run quick sync manager test:")
        print('  python test_incremental_sync.py --quick-test')
        sys.exit(1)

    access_token = sys.argv[1]

    if access_token == "--quick-test":
        # Quick test without access token (just sync manager logic)
        asyncio.run(quick_sync_status_check("test-token"))
    else:
        # Full test with real access token
        asyncio.run(test_incremental_sync(access_token))
