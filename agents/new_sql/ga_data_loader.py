"""
GA Data Loader - Load GA4 Report Data into Doltgres

This module loads Google Analytics 4 report data into Doltgres with:
- Composite primary key support (date + source + medium + deviceCategory)
- ON CONFLICT DO NOTHING upsert (Doltgres compatible)
- Batch loading with progress logging
- Proper SQL escaping for all value types

Mirrors mcp_data_loader.py (Gmail) adapted for GA4's composite keys.
"""

import os
import sys
import psycopg2
import json
from typing import Dict, Any, List, Optional
from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv
from agno.utils.log import logger

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')


# ============================================================================
# Database Connection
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


# ============================================================================
# GA4 Data Transformation
# ============================================================================

def transform_ga_row_to_db_row(
    row: Dict[str, Any],
    dimensions: List[str],
    metrics: List[str]
) -> Dict[str, Any]:
    """
    Transform a flattened GA4 row to a database row.

    Adds metadata columns (last_synced_at, created_at).

    Args:
        row: Flattened GA4 row dict from ga_data_fetcher
        dimensions: List of dimension names
        metrics: List of metric names

    Returns:
        Dict with lowercased column names and metadata
    """

    now = datetime.now(timezone.utc)

    db_row = {}

    # Add dimension values (lowercased keys)
    for dim in dimensions:
        db_row[dim.lower()] = row.get(dim, "")

    # Add metric values (lowercased keys)
    for metric in metrics:
        val = row.get(metric, 0)
        db_row[metric.lower()] = val

    # Add metadata
    db_row["last_synced_at"] = now
    db_row["created_at"] = now

    return db_row


# ============================================================================
# SQL Escaping Utilities
# ============================================================================

def escape_sql_string(value: Any) -> str:
    """Escape single quotes for raw SQL INSERT statements."""
    if value is None or value == '':
        return 'NULL'
    return f"'{str(value).replace(chr(39), chr(39)+chr(39))}'"


def build_ga_insert_statement(
    table_name: str,
    row: Dict[str, Any],
    columns: List[str]
) -> str:
    """
    Build INSERT statement for GA4 data.

    Args:
        table_name: Full table name (schema.table)
        row: Data row
        columns: Column names

    Returns:
        Raw SQL INSERT statement
    """
    values = []
    for col in columns:
        val = row.get(col)

        if val is None or val == '':
            values.append('NULL')
        elif isinstance(val, bool):
            values.append('TRUE' if val else 'FALSE')
        elif isinstance(val, (int, float)):
            values.append(str(val))
        elif isinstance(val, datetime):
            values.append(f"'{val.isoformat()}'")
        else:
            values.append(escape_sql_string(val))

    column_list = ', '.join(columns)
    value_list = ', '.join(values)

    return f"INSERT INTO {table_name} ({column_list}) VALUES ({value_list})"


def build_ga_upsert_statement(
    table_name: str,
    row: Dict[str, Any],
    columns: List[str],
    primary_key_columns: List[str]
) -> str:
    """
    Build INSERT ... ON CONFLICT DO NOTHING for composite primary key.

    Doltgres doesn't support EXCLUDED syntax, so we use DO NOTHING
    to skip duplicates without error.

    Args:
        table_name: Full table name (schema.table)
        row: Data row
        columns: Column names
        primary_key_columns: List of primary key column names

    Returns:
        Raw SQL UPSERT statement

    Example:
        >>> sql = build_ga_upsert_statement(
        ...     "public.ga_report",
        ...     row,
        ...     cols,
        ...     ["date", "source", "medium", "devicecategory"]
        ... )
        INSERT INTO public.ga_report (...) VALUES (...)
        ON CONFLICT (date, source, medium, devicecategory) DO NOTHING
    """
    values = []
    for col in columns:
        val = row.get(col)

        if val is None or val == '':
            values.append('NULL')
        elif isinstance(val, bool):
            values.append('TRUE' if val else 'FALSE')
        elif isinstance(val, (int, float)):
            values.append(str(val))
        elif isinstance(val, datetime):
            values.append(f"'{val.isoformat()}'")
        else:
            values.append(escape_sql_string(val))

    column_list = ', '.join(columns)
    value_list = ', '.join(values)
    pk_list = ', '.join(primary_key_columns)

    upsert_sql = f"""INSERT INTO {table_name} ({column_list}) VALUES ({value_list})
ON CONFLICT ({pk_list}) DO NOTHING"""

    return upsert_sql


# ============================================================================
# Data Loading
# ============================================================================

async def load_ga_data_to_doltgres(
    rows: List[Dict[str, Any]],
    schema_metadata: Dict[str, Any],
    batch_size: int = 100,
    use_upsert: bool = True
) -> Dict[str, Any]:
    """
    Load GA4 report rows into Doltgres with proper error handling.

    Args:
        rows: List of flattened GA4 row dicts
        schema_metadata: Schema metadata from ga_schema_agent
        batch_size: Number of rows per batch (default: 100)
        use_upsert: Use ON CONFLICT DO NOTHING (default: True)

    Returns:
        Dict with load results:
        {
            "status": "success" | "error",
            "table_name": str,
            "rows_loaded": int,
            "rows_failed": int,
            "message": str
        }
    """

    logger.info(f"[GA Data Loader] Starting GA4 data load to Doltgres...")

    table_name = schema_metadata["table_name"]
    schema_name = schema_metadata.get("schema_name", "public")
    full_table_name = f"{schema_name}.{table_name}"
    columns = [col["name"] for col in schema_metadata["columns"]]
    primary_key = schema_metadata.get("primary_key", [])
    dimensions = schema_metadata.get("dimensions", [])
    metrics = schema_metadata.get("metrics", [])

    conn = None
    cursor = None
    rows_loaded = 0
    rows_failed = 0

    try:
        # Step 1: Connect to database
        logger.info("[GA Data Loader] [1/4] Connecting to database...")
        conn = get_db_connection()
        conn.autocommit = False
        cursor = conn.cursor()
        logger.info("[GA Data Loader] Connected")

        # Step 2: Validate schema for Doltgres compatibility
        logger.info(f"[GA Data Loader] [2/4] Validating schema for Doltgres compatibility...")

        try:
            from agents.new_sql.doltgres_compatibility import validate_schema_metadata
            validation_result = validate_schema_metadata(schema_metadata)

            if not validation_result["valid"]:
                logger.error(f"[GA Data Loader] Schema validation failed: {validation_result['errors']}")
                return {
                    "status": "error",
                    "table_name": table_name,
                    "rows_loaded": 0,
                    "rows_failed": 0,
                    "message": f"Schema validation failed: {', '.join(validation_result['errors'])}"
                }

            if validation_result["warnings"]:
                for warning in validation_result["warnings"]:
                    logger.warning(f"[GA Data Loader] Schema warning: {warning}")
        except ImportError:
            logger.warning("[GA Data Loader] doltgres_compatibility not available, skipping validation")

        # Step 3: Create schema and table
        logger.info(f"[GA Data Loader] [3/4] Creating schema and table...")
        cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {schema_name}")
        conn.commit()

        # Generate and execute DDL
        from agents.new_sql.ga_schema_agent import generate_ga_create_table_ddl
        ddl = generate_ga_create_table_ddl(schema_metadata)

        # Split DDL into individual statements
        statements = [s.strip() + ';' for s in ddl.split(';') if s.strip()]
        for statement in statements:
            try:
                cursor.execute(statement)
                conn.commit()
            except Exception as e:
                if "already exists" in str(e).lower():
                    logger.debug(f"[GA Data Loader] Skipping (already exists): {statement[:100]}...")
                    conn.rollback()
                else:
                    raise

        logger.info("[GA Data Loader] Table created/verified")

        # Step 4: Load data
        logger.info(f"[GA Data Loader] [4/4] Loading {len(rows)} rows...")

        for i, row in enumerate(rows):
            try:
                # Transform row
                db_row = transform_ga_row_to_db_row(row, dimensions, metrics)

                # Build INSERT or UPSERT statement
                if use_upsert and primary_key:
                    sql_statement = build_ga_upsert_statement(
                        full_table_name, db_row, columns, primary_key
                    )
                else:
                    sql_statement = build_ga_insert_statement(
                        full_table_name, db_row, columns
                    )

                cursor.execute(sql_statement)
                rows_loaded += 1

                # Commit in batches
                if (i + 1) % batch_size == 0:
                    conn.commit()
                    logger.info(f"[GA Data Loader] Progress: {rows_loaded}/{len(rows)} rows loaded...")

            except Exception as e:
                logger.error(f"[GA Data Loader] Failed to insert row {i}: {e}")
                rows_failed += 1
                conn.rollback()
                continue

        # Final commit
        conn.commit()
        logger.info(f"[GA Data Loader] Load complete: {rows_loaded} rows loaded, {rows_failed} failed")

        return {
            "status": "success",
            "table_name": table_name,
            "rows_loaded": rows_loaded,
            "rows_failed": rows_failed,
            "message": f"Successfully loaded {rows_loaded} rows"
        }

    except Exception as e:
        logger.error(f"[GA Data Loader] Error loading data: {e}", exc_info=True)
        if conn:
            conn.rollback()

        return {
            "status": "error",
            "table_name": table_name,
            "rows_loaded": rows_loaded,
            "rows_failed": len(rows) - rows_loaded,
            "message": f"Failed to load data: {str(e)}",
            "error": str(e)
        }

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# ============================================================================
# Test Function
# ============================================================================

async def test_ga_data_loader():
    """Test GA data loader with sample GA4 data"""

    print("\n" + "="*80)
    print("TESTING GA DATA LOADER (Google Analytics 4)")
    print("="*80)

    # Sample GA4 rows (flattened format)
    sample_rows = [
        {
            "date": "20260210",
            "source": "google",
            "medium": "organic",
            "deviceCategory": "mobile",
            "activeUsers": 150,
            "sessions": 200,
            "screenPageViews": 450
        },
        {
            "date": "20260210",
            "source": "direct",
            "medium": "(none)",
            "deviceCategory": "desktop",
            "activeUsers": 80,
            "sessions": 100,
            "screenPageViews": 300
        }
    ]

    dimensions = ["date", "source", "medium", "deviceCategory"]
    metrics = ["activeUsers", "sessions", "screenPageViews"]

    # Test 1: Transform row
    print("\n[Test 1] Transform GA4 row to DB row")
    db_row = transform_ga_row_to_db_row(sample_rows[0], dimensions, metrics)
    print(f"  ✅ Transformed successfully")
    print(f"  date: {db_row['date']}")
    print(f"  source: {db_row['source']}")
    print(f"  activeusers: {db_row['activeusers']}")
    print(f"  last_synced_at: {db_row['last_synced_at']}")

    # Test 2: Build INSERT statement
    print("\n[Test 2] Build INSERT statement")
    columns = ["date", "source", "medium", "devicecategory", "activeusers", "sessions", "screenpageviews"]
    insert_sql = build_ga_insert_statement("public.test_ga", db_row, columns)
    print(f"  ✅ INSERT statement built")
    print(f"  SQL (first 200 chars): {insert_sql[:200]}...")

    # Test 3: Build UPSERT statement
    print("\n[Test 3] Build UPSERT statement (composite PK)")
    pk_columns = ["date", "source", "medium", "devicecategory"]
    upsert_sql = build_ga_upsert_statement("public.test_ga", db_row, columns, pk_columns)
    print(f"  ✅ UPSERT statement built")
    print(f"  SQL:\n  {upsert_sql}")
    assert "ON CONFLICT (date, source, medium, devicecategory) DO NOTHING" in upsert_sql
    print(f"  ✅ Composite primary key in ON CONFLICT clause")

    print("\n[Summary]")
    print("  ✅ Transform function working")
    print("  ✅ INSERT SQL building working")
    print("  ✅ UPSERT SQL with composite PK working")
    print("  ⚠️ Full database operations require live Doltgres connection")

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test the GA data loader"""
    import asyncio

    asyncio.run(test_ga_data_loader())
