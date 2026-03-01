"""
Schema Registry - Track Uploaded Schemas and Tables

This registry:
1. Tracks schemas/tables uploaded via INJECTION flow
2. Stores metadata about uploaded datasets
3. Provides schema discovery for SQL Agent
4. Links to RAG system for semantic search

Phase 2 Step 4: Schema Registry
"""

import os
import sys
import json
import psycopg2
from typing import Dict, Any, Optional, List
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
# Registry Initialization
# ============================================================================

def initialize_registry():
    """
    Initialize the schema registry table in the database.

    Creates a table to store metadata about uploaded schemas:
    - schema_name: Database schema name
    - table_name: Table name
    - uploaded_by: User ID who uploaded
    - uploaded_at: Timestamp of upload
    - row_count: Number of rows loaded
    - column_count: Number of columns
    - file_info: JSON with file metadata
    - schema_metadata: JSON with full schema details

    This table will be used by:
    1. SQL Agent for schema discovery
    2. RAG system for semantic search
    3. UI for showing available datasets
    """
    logger.info("[Schema Registry] Initializing registry table...")

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Create ai schema if not exists (for system tables)
        cursor.execute("CREATE SCHEMA IF NOT EXISTS ai")

        # Create schema_registry table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ai.schema_registry (
                id SERIAL PRIMARY KEY,
                schema_name VARCHAR(100) NOT NULL,
                table_name VARCHAR(100) NOT NULL,
                full_table_name VARCHAR(200) NOT NULL,
                uploaded_by VARCHAR(100),
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                row_count INTEGER,
                column_count INTEGER,
                file_info JSONB,
                schema_metadata JSONB,
                UNIQUE (schema_name, table_name)
            )
        """)

        # Create index for faster lookups
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_registry_full_table_name
            ON ai.schema_registry(full_table_name)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_registry_uploaded_by
            ON ai.schema_registry(uploaded_by)
        """)

        conn.commit()
        logger.info("[Schema Registry] Registry table initialized")

        cursor.close()
        conn.close()

        return {"status": "success", "message": "Registry initialized"}

    except Exception as e:
        logger.error(f"[Schema Registry] Failed to initialize: {e}", exc_info=True)
        if conn:
            conn.rollback()
        if cursor:
            cursor.close()
        if conn:
            conn.close()

        return {"status": "error", "error": str(e)}


# ============================================================================
# Registry Operations
# ============================================================================

async def register_schema(
    schema_metadata: Dict[str, Any],
    user_id: str,
    row_count: int
) -> Dict[str, Any]:
    """
    Register a newly uploaded schema in the registry.

    Args:
        schema_metadata: Schema metadata from Schema Agent
        user_id: User ID who uploaded the data
        row_count: Number of rows loaded

    Returns:
        Dict with registration result:
        {
            "status": "success" | "error",
            "registry_id": int,
            "message": str
        }

    Example:
        >>> result = await register_schema(schema_metadata, "user123", 1000)
        >>> print(result["registry_id"])
        42
    """
    schema_name = schema_metadata["schema_name"]
    table_name = schema_metadata["table_name"]
    full_table_name = f"{schema_name}.{table_name}"

    logger.info(f"[Schema Registry] Registering {full_table_name}")

    conn = None
    cursor = None

    try:
        # Ensure registry table exists
        initialize_registry()

        conn = get_db_connection()
        cursor = conn.cursor()

        # Prepare data
        column_count = len(schema_metadata["columns"])
        file_info_json = json.dumps(schema_metadata.get("file_info", {}))
        schema_metadata_json = json.dumps(schema_metadata)

        # Check if already registered
        cursor.execute("""
            SELECT id FROM ai.schema_registry
            WHERE schema_name = %s AND table_name = %s
        """, (schema_name, table_name))

        existing = cursor.fetchone()

        if existing:
            # Update existing entry
            registry_id = existing[0]

            cursor.execute("""
                UPDATE ai.schema_registry
                SET uploaded_by = %s,
                    uploaded_at = CURRENT_TIMESTAMP,
                    row_count = %s,
                    column_count = %s,
                    file_info = %s::jsonb,
                    schema_metadata = %s::jsonb
                WHERE id = %s
            """, (user_id, row_count, column_count, file_info_json, schema_metadata_json, registry_id))

            logger.info(f"[Schema Registry] Updated existing entry (ID: {registry_id})")

        else:
            # Insert new entry
            cursor.execute("""
                INSERT INTO ai.schema_registry
                (schema_name, table_name, full_table_name, uploaded_by, row_count, column_count, file_info, schema_metadata)
                VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb)
                RETURNING id
            """, (schema_name, table_name, full_table_name, user_id, row_count, column_count, file_info_json, schema_metadata_json))

            registry_id = cursor.fetchone()[0]

            logger.info(f"[Schema Registry] Registered new entry (ID: {registry_id})")

        conn.commit()
        cursor.close()
        conn.close()

        return {
            "status": "success",
            "registry_id": registry_id,
            "full_table_name": full_table_name,
            "message": f"Schema {full_table_name} registered (ID: {registry_id})"
        }

    except Exception as e:
        logger.error(f"[Schema Registry] Registration failed: {e}", exc_info=True)

        if conn:
            conn.rollback()
        if cursor:
            cursor.close()
        if conn:
            conn.close()

        return {
            "status": "error",
            "error": str(e),
            "message": f"Failed to register schema: {str(e)}"
        }


async def get_registered_schemas(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Get list of registered schemas.

    Args:
        user_id: Optional filter by user ID

    Returns:
        List of registered schemas with metadata

    Example:
        >>> schemas = await get_registered_schemas("user123")
        >>> for schema in schemas:
        ...     print(f"{schema['full_table_name']}: {schema['row_count']} rows")
    """
    logger.info(f"[Schema Registry] Getting registered schemas (user: {user_id or 'all'})")

    conn = None
    cursor = None

    try:
        # Ensure registry table exists
        initialize_registry()

        conn = get_db_connection()
        cursor = conn.cursor()

        if user_id:
            cursor.execute("""
                SELECT
                    id, schema_name, table_name, full_table_name,
                    uploaded_by, uploaded_at, row_count, column_count,
                    file_info, schema_metadata
                FROM ai.schema_registry
                WHERE uploaded_by = %s
                ORDER BY uploaded_at DESC
            """, (user_id,))
        else:
            cursor.execute("""
                SELECT
                    id, schema_name, table_name, full_table_name,
                    uploaded_by, uploaded_at, row_count, column_count,
                    file_info, schema_metadata
                FROM ai.schema_registry
                ORDER BY uploaded_at DESC
            """)

        rows = cursor.fetchall()

        schemas = []
        for row in rows:
            schemas.append({
                "id": row[0],
                "schema_name": row[1],
                "table_name": row[2],
                "full_table_name": row[3],
                "uploaded_by": row[4],
                "uploaded_at": row[5].isoformat() if row[5] else None,
                "row_count": row[6],
                "column_count": row[7],
                "file_info": row[8] if row[8] else {},
                "schema_metadata": row[9] if row[9] else {}
            })

        cursor.close()
        conn.close()

        logger.info(f"[Schema Registry] Found {len(schemas)} registered schemas")

        return schemas

    except Exception as e:
        logger.error(f"[Schema Registry] Failed to get schemas: {e}", exc_info=True)

        if cursor:
            cursor.close()
        if conn:
            conn.close()

        return []


async def get_schema_by_name(schema_name: str, table_name: str) -> Optional[Dict[str, Any]]:
    """
    Get a specific registered schema by name.

    Args:
        schema_name: Database schema name
        table_name: Table name

    Returns:
        Schema metadata dict or None if not found

    Example:
        >>> schema = await get_schema_by_name("public", "customers")
        >>> if schema:
        ...     print(f"Columns: {schema['column_count']}")
    """
    conn = None
    cursor = None

    try:
        initialize_registry()

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                id, schema_name, table_name, full_table_name,
                uploaded_by, uploaded_at, row_count, column_count,
                file_info, schema_metadata
            FROM ai.schema_registry
            WHERE schema_name = %s AND table_name = %s
        """, (schema_name, table_name))

        row = cursor.fetchone()
        cursor.close()
        conn.close()

        if not row:
            return None

        return {
            "id": row[0],
            "schema_name": row[1],
            "table_name": row[2],
            "full_table_name": row[3],
            "uploaded_by": row[4],
            "uploaded_at": row[5].isoformat() if row[5] else None,
            "row_count": row[6],
            "column_count": row[7],
            "file_info": row[8] if row[8] else {},
            "schema_metadata": row[9] if row[9] else {}
        }

    except Exception as e:
        logger.error(f"[Schema Registry] Failed to get schema: {e}", exc_info=True)

        if cursor:
            cursor.close()
        if conn:
            conn.close()

        return None


# ============================================================================
# Test Function
# ============================================================================

async def test_schema_registry():
    """Test the schema registry"""
    print("\n" + "="*80)
    print("TESTING SCHEMA REGISTRY")
    print("="*80)

    # Test 1: Initialize registry
    print("\n[Test 1] Initializing registry...")
    result = initialize_registry()
    if result["status"] == "success":
        print("[OK] Registry initialized")
    else:
        print(f"[FAIL] {result.get('error')}")
        return

    # Test 2: Register a test schema
    print("\n[Test 2] Registering test schema...")

    test_schema_metadata = {
        "schema_name": "public",
        "table_name": "test_customers",
        "columns": [
            {"name": "customer_id", "type": "INTEGER", "original_name": "Customer ID"},
            {"name": "customer_name", "type": "VARCHAR(100)", "original_name": "Customer Name"}
        ],
        "file_info": {
            "filename": "test.csv",
            "size_mb": 0.1
        }
    }

    result = await register_schema(
        schema_metadata=test_schema_metadata,
        user_id="test_user_123",
        row_count=100
    )

    if result["status"] == "success":
        print(f"[OK] Registered: {result['full_table_name']} (ID: {result['registry_id']})")
        registry_id = result["registry_id"]
    else:
        print(f"[FAIL] {result.get('error')}")
        return

    # Test 3: Get registered schemas
    print("\n[Test 3] Getting registered schemas...")
    schemas = await get_registered_schemas("test_user_123")

    if len(schemas) > 0:
        print(f"[OK] Found {len(schemas)} schemas")
        for schema in schemas:
            print(f"  - {schema['full_table_name']}: {schema['row_count']} rows, {schema['column_count']} columns")
    else:
        print("[FAIL] No schemas found")

    # Test 4: Get specific schema
    print("\n[Test 4] Getting specific schema...")
    schema = await get_schema_by_name("public", "test_customers")

    if schema:
        print(f"[OK] Found schema: {schema['full_table_name']}")
        print(f"  Uploaded by: {schema['uploaded_by']}")
        print(f"  Rows: {schema['row_count']}")
        print(f"  Columns: {schema['column_count']}")
    else:
        print("[FAIL] Schema not found")

    # Test 5: Clean up
    print("\n[Test 5] Cleaning up...")
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM ai.schema_registry WHERE id = %s", (registry_id,))
        conn.commit()
        cursor.close()
        conn.close()
        print("[OK] Cleaned up test data")
    except Exception as e:
        print(f"[WARNING] Could not clean up: {e}")

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test the schema registry"""
    import asyncio

    asyncio.run(test_schema_registry())
