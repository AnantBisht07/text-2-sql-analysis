"""
Dolt Version Control Utilities

This module provides utilities for Dolt version control operations:
1. Create commits after data changes
2. Track commit history
3. Branch management (future)

Phase 2 Step 6: Dolt Commit Functionality
"""

import os
import sys
import psycopg2
from typing import Dict, Any, Optional
from pathlib import Path
from datetime import datetime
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
    """
    Get database connection from environment variables.

    Returns:
        psycopg2 connection object
    """
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=int(os.getenv('DB_PORT', 5433)),
        database=os.getenv('DB_DATABASE', 'postgres'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASS', 'password')
    )


# ============================================================================
# Dolt Operations
# ============================================================================

async def dolt_add(table_name: str) -> Dict[str, Any]:
    """
    Stage table for Dolt commit (equivalent to `dolt add <table>`).

    Args:
        table_name: Table name (with or without schema prefix)

    Returns:
        Dict with operation result:
        {
            "status": "success" | "error",
            "message": str
        }

    Example:
        >>> result = await dolt_add("public.customers")
        >>> print(result["status"])
        'success'
    """
    logger.info(f"[Dolt] Staging table: {table_name}")

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Extract just the table name without schema
        # Doltgres DOLT_ADD works with table name only
        if '.' in table_name:
            _, table_only = table_name.split('.', 1)
        else:
            table_only = table_name

        # Dolt SQL command to stage table
        # Note: Doltgres requires SELECT instead of CALL
        cursor.execute(f"SELECT DOLT_ADD('{table_only}')")
        conn.commit()

        logger.info(f"[Dolt] Table staged: {table_name}")

        cursor.close()
        conn.close()

        return {
            "status": "success",
            "message": f"Table {table_name} staged for commit"
        }

    except Exception as e:
        logger.error(f"[Dolt] Failed to stage table: {e}", exc_info=True)

        if conn:
            conn.rollback()
        if cursor:
            cursor.close()
        if conn:
            conn.close()

        return {
            "status": "error",
            "error": str(e),
            "message": f"Failed to stage table: {str(e)}"
        }


async def dolt_commit(
    message: str,
    author_name: str = "SQL Agent",
    author_email: str = "agent@text2sql.ai"
) -> Dict[str, Any]:
    """
    Create a Dolt commit (equivalent to `dolt commit -m "message"`).

    Args:
        message: Commit message
        author_name: Commit author name
        author_email: Commit author email

    Returns:
        Dict with commit result:
        {
            "status": "success" | "error",
            "commit_hash": str,
            "message": str
        }

    Example:
        >>> result = await dolt_commit("Loaded customers: 1000 rows")
        >>> print(result["commit_hash"])
        'abc123def456...'
    """
    logger.info(f"[Dolt] Creating commit: {message}")

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Dolt SQL command to create commit
        # Format: CALL DOLT_COMMIT('-m', 'message', '--author', 'Name <email>')
        author_str = f"{author_name} <{author_email}>"

        cursor.execute(
            "SELECT DOLT_COMMIT('-m', %s, '--author', %s)",
            (message, author_str)
        )

        result = cursor.fetchone()
        commit_hash = result[0] if result else None

        conn.commit()

        logger.info(f"[Dolt] Commit created: {commit_hash}")

        cursor.close()
        conn.close()

        return {
            "status": "success",
            "commit_hash": commit_hash,
            "message": f"Commit created: {commit_hash[:8] if commit_hash else 'unknown'}"
        }

    except Exception as e:
        logger.error(f"[Dolt] Failed to create commit: {e}", exc_info=True)

        if conn:
            conn.rollback()
        if cursor:
            cursor.close()
        if conn:
            conn.close()

        return {
            "status": "error",
            "error": str(e),
            "message": f"Failed to create commit: {str(e)}"
        }


async def create_data_load_commit(
    schema_name: str,
    table_name: str,
    row_count: int,
    filename: str,
    user_id: str
) -> Dict[str, Any]:
    """
    Create a Dolt commit after data loading.

    This is a high-level function that combines dolt_add and dolt_commit
    with a properly formatted commit message.

    Args:
        schema_name: Database schema name
        table_name: Table name
        row_count: Number of rows loaded
        filename: Original filename
        user_id: User who uploaded the data

    Returns:
        Dict with commit result:
        {
            "status": "success" | "error",
            "commit_hash": str,
            "message": str
        }

    Example:
        >>> result = await create_data_load_commit(
        ...     "public", "customers", 1000, "customers.csv", "user123"
        ... )
        >>> print(result["status"])
        'success'
    """
    full_table_name = f"{schema_name}.{table_name}"

    logger.info(f"[Dolt] Creating data load commit for {full_table_name}")

    try:
        # Step 1: Stage the table
        add_result = await dolt_add(full_table_name)

        if add_result["status"] != "success":
            logger.error(f"[Dolt] Failed to stage table: {add_result.get('error')}")
            return add_result

        # Step 2: Create commit with descriptive message
        commit_message = f"Loaded {full_table_name}: {row_count:,} rows from {filename}"

        commit_result = await dolt_commit(
            message=commit_message,
            author_name=f"User {user_id}",
            author_email=f"{user_id}@text2sql.ai"
        )

        if commit_result["status"] == "success":
            logger.info(f"[Dolt] Data load commit created: {commit_result['commit_hash']}")
        else:
            logger.error(f"[Dolt] Failed to create commit: {commit_result.get('error')}")

        return commit_result

    except Exception as e:
        logger.error(f"[Dolt] Data load commit failed: {e}", exc_info=True)

        return {
            "status": "error",
            "error": str(e),
            "message": f"Failed to create data load commit: {str(e)}"
        }


async def get_commit_log(limit: int = 10) -> Dict[str, Any]:
    """
    Get recent Dolt commit history.

    Args:
        limit: Number of commits to retrieve (default: 10)

    Returns:
        Dict with commit log:
        {
            "status": "success" | "error",
            "commits": [
                {
                    "hash": str,
                    "message": str,
                    "author": str,
                    "date": str
                }
            ]
        }

    Example:
        >>> result = await get_commit_log(5)
        >>> for commit in result["commits"]:
        ...     print(f"{commit['hash'][:8]}: {commit['message']}")
    """
    logger.info(f"[Dolt] Getting commit log (limit: {limit})")

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Query Dolt commit log
        cursor.execute(f"""
            SELECT
                commit_hash,
                message,
                committer,
                date
            FROM dolt_log
            ORDER BY date DESC
            LIMIT {limit}
        """)

        rows = cursor.fetchall()

        commits = []
        for row in rows:
            commits.append({
                "hash": row[0],
                "message": row[1],
                "author": row[2],
                "date": row[3].isoformat() if row[3] else None
            })

        cursor.close()
        conn.close()

        logger.info(f"[Dolt] Retrieved {len(commits)} commits")

        return {
            "status": "success",
            "commits": commits
        }

    except Exception as e:
        logger.error(f"[Dolt] Failed to get commit log: {e}", exc_info=True)

        if cursor:
            cursor.close()
        if conn:
            conn.close()

        return {
            "status": "error",
            "error": str(e),
            "commits": []
        }


# ============================================================================
# Test Function
# ============================================================================

async def test_dolt_utils():
    """Test Dolt utilities"""
    print("\n" + "="*80)
    print("TESTING DOLT UTILITIES")
    print("="*80)

    # Test 1: Create a test table
    print("\n[Test 1] Creating test table...")
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        table_name = f"test_dolt_{int(datetime.now().timestamp())}"

        cursor.execute(f"""
            CREATE TABLE {table_name} (
                id INTEGER,
                name VARCHAR(50)
            )
        """)

        cursor.execute(f"""
            INSERT INTO {table_name} VALUES (1, 'Alice'), (2, 'Bob')
        """)

        conn.commit()
        cursor.close()
        conn.close()

        print(f"[OK] Test table created: {table_name}")

    except Exception as e:
        print(f"[FAIL] {e}")
        return

    # Test 2: Stage table
    print("\n[Test 2] Staging table...")
    result = await dolt_add(table_name)

    if result["status"] == "success":
        print(f"[OK] {result['message']}")
    else:
        print(f"[FAIL] {result.get('error')}")

    # Test 3: Create commit
    print("\n[Test 3] Creating commit...")
    result = await dolt_commit("Test commit: loaded test data")

    if result["status"] == "success":
        print(f"[OK] Commit created: {result['commit_hash']}")
        commit_hash = result['commit_hash']
    else:
        print(f"[FAIL] {result.get('error')}")
        commit_hash = None

    # Test 4: Get commit log
    print("\n[Test 4] Getting commit log...")
    result = await get_commit_log(5)

    if result["status"] == "success":
        print(f"[OK] Retrieved {len(result['commits'])} commits")
        if result['commits']:
            print("  Recent commits:")
            for commit in result['commits'][:3]:
                print(f"    {commit['hash'][:8]}: {commit['message'][:50]}")
    else:
        print(f"[FAIL] {result.get('error')}")

    # Test 5: Clean up
    print("\n[Test 5] Cleaning up...")
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(f"DROP TABLE IF EXISTS {table_name}")
        conn.commit()

        # Commit the deletion
        cursor.execute(f"SELECT DOLT_ADD('{table_name}')")
        cursor.execute("SELECT DOLT_COMMIT('-m', 'Cleanup: removed test table')")
        conn.commit()

        cursor.close()
        conn.close()

        print("[OK] Test table dropped")
    except Exception as e:
        print(f"[WARNING] Could not clean up: {e}")

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test Dolt utilities"""
    import asyncio

    asyncio.run(test_dolt_utils())
