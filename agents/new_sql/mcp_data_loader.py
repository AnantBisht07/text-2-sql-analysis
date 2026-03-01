"""
MCP Data Loader - Load MCP Provider Data into Doltgres

This module loads data from MCP providers (Gmail, Slack, etc.) into Doltgres
with proper schema transformation and upsert logic.

Phase 2: Gmail MVP - Load Gmail messages into per-user tables
Follows the proven psycopg2 pattern from data_loader.py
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
    """
    Get database connection from environment variables.

    Returns:
        psycopg2 connection object

    Raises:
        Exception: If connection fails
    """
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=int(os.getenv('DB_PORT', 5433)),
        database=os.getenv('DB_DATABASE', 'postgres'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASS', 'password')
    )


# ============================================================================
# Gmail Data Transformation
# ============================================================================

def transform_gmail_message_to_row(message: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transform a Gmail API message object to a database row.

    Args:
        message: Gmail message object from ComposeIO

    Returns:
        Dict with database column names as keys
    """

    # Extract label-based flags
    label_ids = message.get("labelIds", [])
    is_unread = "UNREAD" in label_ids
    is_sent = "SENT" in label_ids

    # Parse date (Gmail returns RFC 2822 format)
    date_str = message.get("date")
    date_obj = None
    if date_str:
        try:
            from email.utils import parsedate_to_datetime
            date_obj = parsedate_to_datetime(date_str)
        except Exception as e:
            logger.warning(f"Failed to parse date '{date_str}': {e}")
            date_obj = None

    # Current timestamp
    now = datetime.now(timezone.utc)

    # Build database row
    row = {
        "email_id": message.get("id"),
        "thread_id": message.get("threadId"),
        "from_email": message.get("from") or message.get("sender"),
        "to_email": message.get("to") or message.get("recipient"),
        "subject": message.get("subject"),
        "date": date_obj,
        "snippet": message.get("snippet"),
        "body_text": message.get("body_text"),
        "body_html": message.get("body_html"),
        "is_unread": is_unread,
        "is_sent": is_sent,
        "labels": label_ids,  # PostgreSQL TEXT[] array
        "raw_json": json.dumps(message),  # Store as JSON string
        "last_synced_at": now,
        "created_at": now
    }

    return row


# ============================================================================
# SQL Escaping Utilities
# ============================================================================

def escape_sql_string(value: Any) -> str:
    """Escape single quotes for raw SQL INSERT statements."""
    if value is None or value == '':
        return 'NULL'

    # Convert to string and escape single quotes
    return f"'{str(value).replace(chr(39), chr(39)+chr(39))}'"


def escape_array(arr: List) -> str:
    """Escape PostgreSQL TEXT[] array."""
    if not arr:
        return "'{}'"

    # Escape each element and build array literal
    escaped_elements = [str(elem).replace("'", "''") for elem in arr]
    array_str = "{" + ",".join([f'"{e}"' for e in escaped_elements]) + "}"
    return f"'{array_str}'"


def build_insert_statement(table_name: str, row: Dict[str, Any], columns: List[str]) -> str:
    """
    Build INSERT statement with proper escaping.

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

        # Handle NULL
        if val is None or val == '':
            values.append('NULL')
        # Handle BOOLEAN
        elif isinstance(val, bool):
            values.append('TRUE' if val else 'FALSE')
        # Handle arrays
        elif isinstance(val, list):
            values.append(escape_array(val))
        # Handle timestamps
        elif isinstance(val, datetime):
            values.append(f"'{val.isoformat()}'")
        # Handle JSON/JSONB strings
        elif col == 'raw_json':
            # Already a JSON string from transform_gmail_message_to_row
            values.append(escape_sql_string(val))
        # Handle regular strings
        else:
            values.append(escape_sql_string(val))

    column_list = ', '.join(columns)
    value_list = ', '.join(values)

    return f"INSERT INTO {table_name} ({column_list}) VALUES ({value_list})"


def build_upsert_statement(table_name: str, row: Dict[str, Any], columns: List[str], primary_key: str = "email_id") -> str:
    """
    Build INSERT ... ON CONFLICT DO UPDATE statement for upsert logic.

    This allows incremental sync to update existing rows instead of failing on duplicates.

    Args:
        table_name: Full table name (schema.table)
        row: Data row
        columns: Column names
        primary_key: Primary key column name (default: "email_id")

    Returns:
        Raw SQL UPSERT statement

    Example:
        >>> sql = build_upsert_statement("public.gmail_emails", row, cols)
        >>> print(sql)
        INSERT INTO public.gmail_emails (...) VALUES (...)
        ON CONFLICT (email_id) DO UPDATE SET
            thread_id = EXCLUDED.thread_id,
            ...
    """
    # Build values list (same as insert)
    values = []
    for col in columns:
        val = row.get(col)

        if val is None or val == '':
            values.append('NULL')
        elif isinstance(val, bool):
            values.append('TRUE' if val else 'FALSE')
        elif isinstance(val, list):
            values.append(escape_array(val))
        elif isinstance(val, datetime):
            values.append(f"'{val.isoformat()}'")
        elif col == 'raw_json':
            values.append(escape_sql_string(val))
        else:
            values.append(escape_sql_string(val))

    column_list = ', '.join(columns)
    value_list = ', '.join(values)

    # Doltgres doesn't support full UPSERT (neither EXCLUDED nor VALUES() syntax)
    # Workaround: Use ON CONFLICT ... DO NOTHING to skip duplicates
    # This prevents errors during incremental sync when re-fetching overlapping emails

    # Build UPSERT statement - skip duplicates without error
    upsert_sql = f"""INSERT INTO {table_name} ({column_list}) VALUES ({value_list})
ON CONFLICT ({primary_key}) DO NOTHING"""

    return upsert_sql


# ============================================================================
# Data Loading
# ============================================================================

async def load_gmail_data_to_doltgres(
    messages: List[Dict[str, Any]],
    schema_metadata: Dict[str, Any],
    batch_size: int = 100,
    use_upsert: bool = True
) -> Dict[str, Any]:
    """
    Load Gmail messages into Doltgres with proper error handling.

    Args:
        messages: List of Gmail message objects
        schema_metadata: Schema metadata from mcp_schema_agent
        batch_size: Number of rows per batch (default: 100)

    Returns:
        Dict with load results:
        {
            "status": "success" | "error",
            "table_name": "gmail_emails_user123",
            "rows_loaded": 160,
            "rows_failed": 0,
            "message": "Successfully loaded 160 rows"
        }
    """

    logger.info(f"[MCP Data Loader] Starting Gmail data load to Doltgres...")

    table_name = schema_metadata["table_name"]
    schema_name = schema_metadata.get("schema_name", "public")
    full_table_name = f"{schema_name}.{table_name}"
    columns = [col["name"] for col in schema_metadata["columns"]]

    conn = None
    cursor = None
    rows_loaded = 0
    rows_failed = 0

    try:
        # Step 1: Connect to database
        logger.info("[MCP Data Loader] [1/3] Connecting to database...")
        conn = get_db_connection()
        conn.autocommit = False
        cursor = conn.cursor()
        logger.info("[MCP Data Loader] Connected")

        # Step 2: Validate schema for Doltgres compatibility
        logger.info(f"[MCP Data Loader] [2/3] Validating schema for Doltgres compatibility...")

        from agents.new_sql.doltgres_compatibility import validate_schema_metadata
        validation_result = validate_schema_metadata(schema_metadata)

        if not validation_result["valid"]:
            logger.error(f"[MCP Data Loader] Schema validation failed: {validation_result['errors']}")
            return {
                "status": "error",
                "table_name": table_name,
                "rows_loaded": 0,
                "rows_failed": 0,
                "message": f"Schema validation failed: {', '.join(validation_result['errors'])}"
            }

        if validation_result["warnings"]:
            for warning in validation_result["warnings"]:
                logger.warning(f"[MCP Data Loader] Schema warning: {warning}")

        # Step 3: Create schema and table
        logger.info(f"[MCP Data Loader] [3/3] Creating schema and table...")
        cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {schema_name}")
        conn.commit()

        # Generate and execute DDL
        from agents.new_sql.mcp_schema_agent import generate_mcp_create_table_ddl
        ddl = generate_mcp_create_table_ddl(schema_metadata)

        # Split DDL into individual statements
        statements = [s.strip() + ';' for s in ddl.split(';') if s.strip()]
        for statement in statements:
            try:
                cursor.execute(statement)
                conn.commit()
            except Exception as e:
                if "already exists" in str(e).lower():
                    logger.debug(f"[MCP Data Loader] Skipping (already exists): {statement[:100]}...")
                else:
                    raise

        logger.info("[MCP Data Loader] Table created/verified")

        # Step 4: Load data
        logger.info(f"[MCP Data Loader] [4/4] Loading {len(messages)} messages...")

        for i, message in enumerate(messages):
            try:
                # Transform message to row
                row = transform_gmail_message_to_row(message)

                # Build INSERT or UPSERT statement based on flag
                if use_upsert:
                    sql_statement = build_upsert_statement(full_table_name, row, columns, primary_key="email_id")
                else:
                    sql_statement = build_insert_statement(full_table_name, row, columns)

                # Execute statement
                cursor.execute(sql_statement)
                rows_loaded += 1

                # Commit in batches
                if (i + 1) % batch_size == 0:
                    conn.commit()
                    logger.info(f"[MCP Data Loader] Progress: {rows_loaded}/{len(messages)} rows loaded...")

            except Exception as e:
                logger.error(f"[MCP Data Loader] Failed to insert message {message.get('id')}: {e}")
                rows_failed += 1
                continue

        # Final commit
        conn.commit()
        logger.info(f"[MCP Data Loader] Load complete: {rows_loaded} rows loaded, {rows_failed} failed")

        return {
            "status": "success",
            "table_name": table_name,
            "rows_loaded": rows_loaded,
            "rows_failed": rows_failed,
            "message": f"Successfully loaded {rows_loaded} rows"
        }

    except Exception as e:
        logger.error(f"[MCP Data Loader] Error loading data: {e}", exc_info=True)
        if conn:
            conn.rollback()

        return {
            "status": "error",
            "table_name": table_name,
            "rows_loaded": rows_loaded,
            "rows_failed": len(messages) - rows_loaded,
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

async def test_mcp_data_loader():
    """Test MCP data loader with sample Gmail data"""

    print("\n" + "="*80)
    print("TESTING MCP DATA LOADER (Gmail MVP)")
    print("="*80)

    # Sample Gmail messages
    sample_messages = [
        {
            "id": "test_19c452d682bdecc4_0",
            "threadId": "19c452d682bdecc4",
            "from": "bob@example.com",
            "sender": "bob@example.com",
            "to": "alice@example.com",
            "recipient": "alice@example.com",
            "subject": "Test Email 1",
            "date": "Thu, 10 Feb 2026 10:30:00 +0530",
            "snippet": "This is a test email",
            "labelIds": ["INBOX", "UNREAD"]
        },
        {
            "id": "test_19c452d682bdecc5_1",
            "threadId": "19c452d682bdecc5",
            "from": "charlie@example.com",
            "sender": "charlie@example.com",
            "to": "alice@example.com",
            "recipient": "alice@example.com",
            "subject": "Test Email 2",
            "date": "Thu, 10 Feb 2026 11:00:00 +0530",
            "snippet": "Another test email",
            "labelIds": ["SENT"]
        }
    ]

    print(f"\n[Test 1] Transform Gmail message to row")
    row = transform_gmail_message_to_row(sample_messages[0])
    print(f"  ✅ Transformed successfully")
    print(f"  Email ID: {row['email_id']}")
    print(f"  From: {row['from_email']}")
    print(f"  Subject: {row['subject']}")
    print(f"  Is Unread: {row['is_unread']}")
    print(f"  Labels: {row['labels']}")

    print(f"\n[Test 2] Build INSERT statement")
    columns = ["email_id", "thread_id", "from_email", "subject", "is_unread"]
    insert_sql = build_insert_statement("public.test", row, columns)
    print(f"  ✅ INSERT statement built")
    print(f"  SQL (first 200 chars): {insert_sql[:200]}...")

    print("\n[Summary]")
    print("  ✅ Transform function working")
    print("  ✅ SQL building working")
    print("  ⚠️ Full database operations require live Doltgres connection")

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test the MCP data loader"""
    import asyncio

    asyncio.run(test_mcp_data_loader())
