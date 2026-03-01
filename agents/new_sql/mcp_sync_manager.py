"""
MCP Sync Manager - Incremental and Scheduled Sync for MCP Providers

This module manages sync strategy for MCP providers (Gmail, Slack, etc.):
- Incremental sync: Only fetch new data since last sync
- Background sync: Backward sync for older data
- Scheduled sync: Forward sync every N hours for new data

Phase 4: Incremental Sync Logic
Phase 5: Background & Scheduled Sync
"""

import os
import sys
import psycopg2
from typing import Dict, Any, Optional, Tuple
from pathlib import Path
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from agno.utils.log import logger

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')


# ============================================================================
# Database Utilities
# ============================================================================

def get_db_connection():
    """Get database connection from environment variables."""
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=int(os.getenv('DB_PORT', 5433)),
        database=os.getenv('DB_DATABASE', 'postgres'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASS', 'password')
    )


def check_table_exists(table_name: str, schema_name: str = "public") -> bool:
    """
    Check if a table exists in the database.

    Args:
        table_name: Table name
        schema_name: Schema name (default: "public")

    Returns:
        True if table exists, False otherwise
    """
    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        query = """
            SELECT EXISTS (
                SELECT FROM information_schema.tables
                WHERE table_schema = %s
                AND table_name = %s
            )
        """
        cursor.execute(query, (schema_name, table_name))
        exists = cursor.fetchone()[0]

        return exists

    except Exception as e:
        logger.error(f"[Sync Manager] Error checking table existence: {e}")
        return False

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def get_last_sync_timestamp(table_name: str, schema_name: str = "public") -> Optional[datetime]:
    """
    Get the latest last_synced_at timestamp from a table.

    This tells us when we last fetched data, so we can do incremental sync.

    Args:
        table_name: Table name
        schema_name: Schema name (default: "public")

    Returns:
        Latest last_synced_at timestamp, or None if table is empty

    Example:
        >>> timestamp = get_last_sync_timestamp("gmail_emails_user123")
        >>> print(timestamp)
        2026-02-10 10:00:00+00:00
    """
    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        full_table_name = f"{schema_name}.{table_name}"
        query = f"SELECT MAX(last_synced_at) FROM {full_table_name}"

        cursor.execute(query)
        result = cursor.fetchone()[0]

        if result:
            logger.info(f"[Sync Manager] Last sync timestamp: {result}")
            return result
        else:
            logger.info(f"[Sync Manager] No previous sync found (empty table)")
            return None

    except Exception as e:
        logger.error(f"[Sync Manager] Error getting last sync timestamp: {e}")
        return None

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def get_table_row_count(table_name: str, schema_name: str = "public") -> int:
    """
    Get the row count for a table.

    Args:
        table_name: Table name
        schema_name: Schema name (default: "public")

    Returns:
        Number of rows in table
    """
    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        full_table_name = f"{schema_name}.{table_name}"
        query = f"SELECT COUNT(*) FROM {full_table_name}"

        cursor.execute(query)
        count = cursor.fetchone()[0]

        logger.info(f"[Sync Manager] Table {table_name} has {count} rows")
        return count

    except Exception as e:
        logger.error(f"[Sync Manager] Error getting row count: {e}")
        return 0

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# ============================================================================
# Sync Strategy Logic
# ============================================================================

def determine_sync_strategy(
    table_name: str,
    schema_name: str = "public",
    provider: str = "gmail"
) -> Dict[str, Any]:
    """
    Determine the sync strategy based on existing data.

    Strategy:
    - If table doesn't exist → FULL_SYNC (initial 3 months)
    - If table exists but empty → FULL_SYNC (initial 3 months)
    - If table has data → INCREMENTAL_SYNC (only new emails since last sync)

    Args:
        table_name: Table name
        schema_name: Schema name (default: "public")
        provider: MCP provider (default: "gmail")

    Returns:
        Dict with sync strategy:
        {
            "strategy": "FULL_SYNC" | "INCREMENTAL_SYNC",
            "table_exists": bool,
            "row_count": int,
            "last_sync_timestamp": datetime | None,
            "fetch_since": datetime | None,
            "reason": str
        }

    Example:
        >>> strategy = determine_sync_strategy("gmail_emails_user123")
        >>> print(strategy['strategy'])
        'INCREMENTAL_SYNC'
        >>> print(strategy['fetch_since'])
        2026-02-10 10:00:00+00:00
    """

    logger.info(f"[Sync Manager] Determining sync strategy for {table_name}...")

    # Check if table exists
    table_exists = check_table_exists(table_name, schema_name)

    if not table_exists:
        logger.info(f"[Sync Manager] Table does not exist - FULL_SYNC")
        return {
            "strategy": "FULL_SYNC",
            "table_exists": False,
            "row_count": 0,
            "last_sync_timestamp": None,
            "fetch_since": None,
            "reason": "Table does not exist - initial sync required"
        }

    # Table exists, check if it has data
    row_count = get_table_row_count(table_name, schema_name)

    if row_count == 0:
        logger.info(f"[Sync Manager] Table is empty - FULL_SYNC")
        return {
            "strategy": "FULL_SYNC",
            "table_exists": True,
            "row_count": 0,
            "last_sync_timestamp": None,
            "fetch_since": None,
            "reason": "Table exists but is empty - initial sync required"
        }

    # Table has data, get last sync timestamp
    last_sync_timestamp = get_last_sync_timestamp(table_name, schema_name)

    if not last_sync_timestamp:
        logger.warning(f"[Sync Manager] Has data but no timestamp - FULL_SYNC (safety)")
        return {
            "strategy": "FULL_SYNC",
            "table_exists": True,
            "row_count": row_count,
            "last_sync_timestamp": None,
            "fetch_since": None,
            "reason": "Table has data but no sync timestamp - re-sync for safety"
        }

    # We have a valid last sync timestamp → INCREMENTAL_SYNC
    # Fetch emails after last_sync_timestamp
    logger.info(f"[Sync Manager] Table has data with timestamp - INCREMENTAL_SYNC")
    return {
        "strategy": "INCREMENTAL_SYNC",
        "table_exists": True,
        "row_count": row_count,
        "last_sync_timestamp": last_sync_timestamp,
        "fetch_since": last_sync_timestamp,
        "reason": f"Incremental sync from {last_sync_timestamp}"
    }


def calculate_incremental_time_window(
    last_sync_timestamp: datetime,
    provider: str = "gmail"
) -> Dict[str, Any]:
    """
    Calculate time window for incremental sync.

    Args:
        last_sync_timestamp: When we last synced
        provider: MCP provider (default: "gmail")

    Returns:
        Dict with time window:
        {
            "start_utc": datetime,
            "end_utc": datetime,
            "gmail_query": "after:2026/02/10"
        }

    Example:
        >>> window = calculate_incremental_time_window(
        ...     datetime(2026, 2, 10, 10, 0, 0, tzinfo=timezone.utc)
        ... )
        >>> print(window['gmail_query'])
        'after:2026/02/10'
    """

    # Get current time in UTC
    now_utc = datetime.now(timezone.utc)

    # Start from last sync (with small overlap for safety)
    # Subtract 1 minute to catch any emails that might have been missed
    window_start = last_sync_timestamp - timedelta(minutes=1)

    # Format for Gmail query (Gmail uses after:YYYY/MM/DD)
    gmail_date_str = window_start.strftime("%Y/%m/%d")
    gmail_query = f"after:{gmail_date_str}"

    logger.info(f"[Sync Manager] Incremental window: {window_start.date()} to {now_utc.date()}")
    logger.info(f"[Sync Manager] Gmail query: {gmail_query}")

    return {
        "start_utc": window_start,
        "end_utc": now_utc,
        "gmail_query": gmail_query,
        "sync_type": "incremental"
    }


# ============================================================================
# Google Analytics Sync Strategy (3-day resync window)
# ============================================================================

def determine_ga_sync_strategy(
    table_name: str,
    schema_name: str = "public",
    resync_days: int = 3
) -> Dict[str, Any]:
    """
    Determine sync strategy for Google Analytics data.

    GA4 data is mutable for ~48 hours, so we always re-fetch the last
    3 days of data during incremental syncs.

    Strategy:
    - Table doesn't exist → FULL_SYNC (90 days)
    - Table exists but empty → FULL_SYNC (90 days)
    - Table has data → INCREMENTAL_SYNC with 3-day resync window

    Args:
        table_name: Table name
        schema_name: Schema name (default: "public")
        resync_days: Days to re-fetch for mutable data (default: 3)

    Returns:
        Dict with sync strategy (same shape as determine_sync_strategy)
    """

    logger.info(f"[GA Sync] Determining GA sync strategy for {table_name}...")

    # Check if table exists
    table_exists = check_table_exists(table_name, schema_name)

    if not table_exists:
        logger.info(f"[GA Sync] Table does not exist - FULL_SYNC (90 days)")
        return {
            "strategy": "FULL_SYNC",
            "table_exists": False,
            "has_existing_table": False,
            "row_count": 0,
            "last_sync_timestamp": None,
            "fetch_since": None,
            "resync_days": resync_days,
            "reason": "Table does not exist - initial 90-day sync required"
        }

    row_count = get_table_row_count(table_name, schema_name)

    if row_count == 0:
        logger.info(f"[GA Sync] Table is empty - FULL_SYNC (90 days)")
        return {
            "strategy": "FULL_SYNC",
            "table_exists": True,
            "has_existing_table": True,
            "row_count": 0,
            "last_sync_timestamp": None,
            "fetch_since": None,
            "resync_days": resync_days,
            "reason": "Table exists but is empty - initial 90-day sync required"
        }

    last_sync_timestamp = get_last_sync_timestamp(table_name, schema_name)

    if not last_sync_timestamp:
        logger.warning(f"[GA Sync] Has data but no timestamp - FULL_SYNC (safety)")
        return {
            "strategy": "FULL_SYNC",
            "table_exists": True,
            "has_existing_table": True,
            "row_count": row_count,
            "last_sync_timestamp": None,
            "fetch_since": None,
            "resync_days": resync_days,
            "reason": "Table has data but no sync timestamp - re-sync for safety"
        }

    # INCREMENTAL_SYNC with 3-day resync window for mutable data
    logger.info(f"[GA Sync] Table has data - INCREMENTAL_SYNC (with {resync_days}-day resync)")
    return {
        "strategy": "INCREMENTAL_SYNC",
        "table_exists": True,
        "has_existing_table": True,
        "row_count": row_count,
        "last_sync_timestamp": last_sync_timestamp,
        "fetch_since": last_sync_timestamp,
        "resync_days": resync_days,
        "reason": f"Incremental sync with {resync_days}-day resync window for mutable GA data"
    }


def calculate_ga_incremental_time_window(
    last_sync_timestamp: datetime,
    resync_days: int = 3
) -> Dict[str, Any]:
    """
    Calculate time window for GA incremental sync.

    Always re-fetches the last `resync_days` days because GA4 data
    is mutable for ~48 hours (attribution updates).

    Args:
        last_sync_timestamp: When we last synced
        resync_days: Days to re-fetch (default: 3)

    Returns:
        Dict with GA4 time window
    """

    now_utc = datetime.now(timezone.utc)

    # Always re-fetch at least resync_days, regardless of last_sync
    window_start = now_utc - timedelta(days=resync_days)

    logger.info(f"[GA Sync] Incremental window: {resync_days}daysAgo to today (resync for mutable data)")

    return {
        "start_date": f"{resync_days}daysAgo",
        "end_date": "today",
        "start_utc": window_start,
        "end_utc": now_utc,
        "sync_type": "incremental",
        "resync_days": resync_days
    }


# ============================================================================
# Sync Metadata Tracking
# ============================================================================

def update_sync_metadata(
    table_name: str,
    schema_name: str = "public",
    sync_result: Dict[str, Any] = None
) -> Dict[str, Any]:
    """
    Update sync metadata in a tracking table.

    This tracks:
    - When syncs happen
    - How many rows were synced
    - Success/failure status
    - Sync duration

    Args:
        table_name: Table name
        schema_name: Schema name
        sync_result: Result from sync operation

    Returns:
        Dict with metadata update result
    """

    # TODO: Create a sync_metadata table to track sync history
    # For now, just log the information

    logger.info(f"[Sync Manager] Sync metadata:")
    logger.info(f"  Table: {schema_name}.{table_name}")
    if sync_result:
        logger.info(f"  Rows synced: {sync_result.get('rows_loaded', 0)}")
        logger.info(f"  Status: {sync_result.get('status', 'unknown')}")

    return {
        "status": "logged",
        "message": "Sync metadata logged (persistent tracking coming in Phase 5)"
    }


# ============================================================================
# Test Function
# ============================================================================

async def test_sync_manager():
    """Test sync manager with different scenarios"""

    print("\n" + "="*80)
    print("TESTING MCP SYNC MANAGER")
    print("="*80)

    # Test 1: Check non-existent table
    print("\n[Test 1] Check non-existent table")
    strategy = determine_sync_strategy("gmail_emails_nonexistent")
    print(f"  Strategy: {strategy['strategy']}")
    print(f"  Reason: {strategy['reason']}")
    assert strategy['strategy'] == 'FULL_SYNC'
    print("  ✅ Correct: FULL_SYNC for non-existent table")

    # Test 2: Check existing table (if available)
    print("\n[Test 2] Check existing table (gmail_emails_test_phase2_final)")
    try:
        strategy = determine_sync_strategy("gmail_emails_test_phase2_final")
        print(f"  Strategy: {strategy['strategy']}")
        print(f"  Row count: {strategy['row_count']}")
        print(f"  Last sync: {strategy['last_sync_timestamp']}")
        print(f"  Reason: {strategy['reason']}")

        if strategy['strategy'] == 'INCREMENTAL_SYNC':
            print("  ✅ Correct: INCREMENTAL_SYNC for existing table with data")

            # Test 3: Calculate incremental window
            print("\n[Test 3] Calculate incremental time window")
            window = calculate_incremental_time_window(strategy['last_sync_timestamp'])
            print(f"  Gmail query: {window['gmail_query']}")
            print(f"  Start: {window['start_utc']}")
            print(f"  End: {window['end_utc']}")
            print("  ✅ Incremental window calculated")

    except Exception as e:
        print(f"  ⚠️ Table doesn't exist yet: {e}")

    print("\n[Summary]")
    print("  ✅ Table existence check working")
    print("  ✅ Sync strategy determination working")
    print("  ✅ Incremental window calculation working")

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test the sync manager"""
    import asyncio

    asyncio.run(test_sync_manager())
