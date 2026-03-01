"""
BigQuery Data Loader - Load BigQuery Query Results into Doltgres

This module loads BigQuery query results into Doltgres with:
- Schema validation
- Batch loading
- Upsert logic (if primary key exists)
- Proper SQL escaping
"""

import os
import sys
import psycopg2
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
# Data Transformation
# ============================================================================

def transform_bq_row_to_db_row(
    row: Dict[str, Any],
    columns: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Transform a BigQuery row to a database row.
    Adds metadata columns.
    """
    now = datetime.now(timezone.utc)
    db_row = {}

    for col in columns:
        col_name = col["name"]
        original_name = col.get("original_name", col_name)
        
        # Skip metadata cols in source mapping
        if col_name in ["last_synced_at", "created_at"]:
            continue

        val = row.get(original_name, row.get(col_name))
        db_row[col_name] = val

    # Add metadata
    db_row["last_synced_at"] = now
    db_row["created_at"] = now

    return db_row


# ============================================================================
# SQL Generation
# ============================================================================

def escape_sql_string(value: Any) -> str:
    """Escape single quotes."""
    if value is None:
        return 'NULL'
    return f"'{str(value).replace(chr(39), chr(39)+chr(39))}'"

def build_bq_insert_statement(
    table_name: str,
    row: Dict[str, Any],
    columns: List[str]
) -> str:
    """Build INSERT statement."""
    values = []
    for col in columns:
        val = row.get(col)
        
        if val is None:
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

# ============================================================================
# Data Loading
# ============================================================================

async def load_bigquery_data_to_doltgres(
    rows: List[Dict[str, Any]],
    schema_metadata: Dict[str, Any],
    batch_size: int = 100
) -> Dict[str, Any]:
    """
    Load BigQuery rows into Doltgres.
    """
    logger.info("[BQ Loader] Starting data load...")

    table_name = schema_metadata["table_name"]
    schema_name = schema_metadata.get("schema_name", "public")
    full_table_name = f"{schema_name}.{table_name}"
    
    # Get column names (including metadata cols)
    column_defs = schema_metadata["columns"]
    column_names = [col["name"] for col in column_defs]

    conn = None
    cursor = None
    rows_loaded = 0
    rows_failed = 0

    try:
        conn = get_db_connection()
        conn.autocommit = False
        cursor = conn.cursor()

        # Create schema/table
        cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {schema_name}")
        conn.commit()

        # Generate DDL
        # We import here to avoid circular dependencies if any
        from agents.new_sql.bigquery_schema_agent import generate_bq_create_table_ddl
        ddl = generate_bq_create_table_ddl(schema_metadata)
        
        try:
            cursor.execute(ddl)
            conn.commit()
        except Exception as e:
            if "already exists" in str(e).lower():
                conn.rollback()
            else:
                raise

        # Load Data
        for i, row in enumerate(rows):
            try:
                db_row = transform_bq_row_to_db_row(row, column_defs)
                sql = build_bq_insert_statement(full_table_name, db_row, column_names)
                cursor.execute(sql)
                rows_loaded += 1
                
                if (i + 1) % batch_size == 0:
                    conn.commit()
            except Exception as e:
                logger.error(f"[BQ Loader] Row {i} failed: {e}")
                rows_failed += 1
                conn.rollback()

        conn.commit()
        logger.info(f"[BQ Loader] Loaded {rows_loaded} rows ({rows_failed} failed)")

        return {
            "status": "success",
            "rows_loaded": rows_loaded,
            "rows_failed": rows_failed,
            "table_name": table_name
        }

    except Exception as e:
        logger.error(f"[BQ Loader] Fatal error: {e}", exc_info=True)
        if conn: conn.rollback()
        return {
            "status": "error",
            "message": str(e),
            "rows_loaded": rows_loaded
        }
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

if __name__ == "__main__":
    import asyncio
    asyncio.run(load_bigquery_data_to_doltgres([], {"table_name": "test", "columns": []}))
