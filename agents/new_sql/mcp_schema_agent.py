"""
MCP Schema Agent - Dynamic Schema Inference from API Data

This agent infers database schemas from live MCP provider data (Gmail, Slack, etc.)
Similar to schema_agent.py but works with JSON API responses instead of CSV files.

Phase 1: Gmail MVP - Infer schema from Gmail API messages
"""

import os
import sys
from typing import Dict, Any, List, Optional
from pathlib import Path
from dotenv import load_dotenv
from agno.utils.log import logger

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')


# ============================================================================
# Gmail Schema Inference
# ============================================================================

async def infer_schema_from_gmail_data(
    gmail_messages: List[Dict[str, Any]],
    user_id: str,
    table_name: Optional[str] = None,
    schema_name: str = "public"
) -> Dict[str, Any]:
    """
    Infer database schema from Gmail API messages.

    Args:
        gmail_messages: List of Gmail message objects from API
        user_id: User ID for table naming (gmail_{user_id})
        table_name: Optional custom table name
        schema_name: Database schema name (default: "public")

    Returns:
        Schema metadata dict:
        {
            "table_name": "gmail_emails_user123",
            "schema_name": "public",
            "provider": "gmail",
            "columns": [
                {
                    "name": "email_id",
                    "type": "VARCHAR(255)",
                    "original_name": "id"
                },
                ...
            ],
            "sample_data": [...]
        }

    Example:
        >>> messages = [
        ...     {
        ...         "id": "18abc123",
        ...         "threadId": "18abc123",
        ...         "snippet": "Hello world...",
        ...         "payload": {
        ...             "headers": [
        ...                 {"name": "From", "value": "bob@example.com"},
        ...                 {"name": "Subject", "value": "Test email"}
        ...             ]
        ...         }
        ...     }
        ... ]
        >>> schema = await infer_schema_from_gmail_data(messages, "user123")
        >>> print(schema['table_name'])
        'gmail_emails_user123'
    """

    logger.info(f"[MCP Schema Agent] Inferring schema from {len(gmail_messages)} Gmail messages...")

    if not gmail_messages:
        raise ValueError("No Gmail messages provided for schema inference")

    # Generate table name
    if table_name is None:
        # Format: gmail_emails_{user_id}
        safe_user_id = str(user_id).replace("-", "_").replace("@", "_")[:20]
        table_name = f"gmail_emails_{safe_user_id}"

    # Validate table name for Doltgres compatibility
    from agents.new_sql.doltgres_compatibility import validate_table_name
    table_validation = validate_table_name(table_name)

    if not table_validation["valid"]:
        logger.error(f"[MCP Schema Agent] Invalid table name: {table_validation['errors']}")
        raise ValueError(f"Invalid table name: {', '.join(table_validation['errors'])}")

    if table_validation["warnings"]:
        for warning in table_validation["warnings"]:
            logger.warning(f"[MCP Schema Agent] Table name warning: {warning}")

    # Use validated/truncated table name
    table_name = table_validation["name"]

    logger.info(f"[MCP Schema Agent] Table name: {table_name}")

    # Define Gmail schema (standardized across all users)
    # This is based on Gmail API message structure
    columns = [
        {
            "name": "email_id",
            "type": "VARCHAR(255)",
            "original_name": "id",
            "description": "Gmail message ID",
            "nullable": False
        },
        {
            "name": "thread_id",
            "type": "VARCHAR(255)",
            "original_name": "threadId",
            "description": "Gmail thread ID",
            "nullable": True
        },
        {
            "name": "from_email",
            "type": "VARCHAR(500)",
            "original_name": "From (header)",
            "description": "Sender email address",
            "nullable": True
        },
        {
            "name": "to_email",
            "type": "TEXT",
            "original_name": "To (header)",
            "description": "Recipient email addresses",
            "nullable": True
        },
        {
            "name": "subject",
            "type": "VARCHAR(1000)",
            "original_name": "Subject (header)",
            "description": "Email subject line",
            "nullable": True
        },
        {
            "name": "date",
            "type": "TIMESTAMP",
            "original_name": "Date (header)",
            "description": "Email send date/time",
            "nullable": True
        },
        {
            "name": "snippet",
            "type": "TEXT",
            "original_name": "snippet",
            "description": "Email preview text",
            "nullable": True
        },
        {
            "name": "body_text",
            "type": "TEXT",
            "original_name": "body (text/plain)",
            "description": "Email body (plain text)",
            "nullable": True
        },
        {
            "name": "body_html",
            "type": "TEXT",
            "original_name": "body (text/html)",
            "description": "Email body (HTML)",
            "nullable": True
        },
        {
            "name": "is_unread",
            "type": "BOOLEAN",
            "original_name": "UNREAD (label)",
            "description": "Email is unread",
            "nullable": False,
            "default": "false"
        },
        {
            "name": "is_sent",
            "type": "BOOLEAN",
            "original_name": "SENT (label)",
            "description": "Email is in sent folder",
            "nullable": False,
            "default": "false"
        },
        {
            "name": "labels",
            "type": "TEXT[]",
            "original_name": "labelIds",
            "description": "Gmail labels array",
            "nullable": True
        },
        {
            "name": "raw_json",
            "type": "JSONB",
            "original_name": "raw API response",
            "description": "Full Gmail API response for extensibility",
            "nullable": True
        },
        {
            "name": "last_synced_at",
            "type": "TIMESTAMP",
            "original_name": "sync_timestamp",
            "description": "Last sync timestamp",
            "nullable": False,
            "default": "CURRENT_TIMESTAMP"
        },
        {
            "name": "created_at",
            "type": "TIMESTAMP",
            "original_name": "created_at",
            "description": "Row creation timestamp",
            "nullable": False,
            "default": "CURRENT_TIMESTAMP"
        }
    ]

    # Build schema metadata
    schema_metadata = {
        "table_name": table_name,
        "schema_name": schema_name,
        "provider": "gmail",
        "user_id": user_id,
        "columns": columns,
        "sample_data": gmail_messages[:5],  # Keep first 5 for reference
        "total_messages_analyzed": len(gmail_messages),
        "primary_key": "email_id",
        "indexes": [
            {"columns": ["email_id"], "unique": True},
            {"columns": ["date"], "unique": False},
            {"columns": ["from_email"], "unique": False},
            {"columns": ["is_unread"], "unique": False}
        ]
    }

    logger.info(f"[MCP Schema Agent] Schema inferred: {len(columns)} columns")
    logger.info(f"[MCP Schema Agent] Primary key: email_id")

    return schema_metadata


# ============================================================================
# DDL Generation for MCP Schemas
# ============================================================================

def generate_mcp_create_table_ddl(schema_metadata: Dict[str, Any]) -> str:
    """
    Generate CREATE TABLE DDL from MCP schema metadata.

    Args:
        schema_metadata: Schema metadata from infer_schema_from_gmail_data()

    Returns:
        SQL CREATE TABLE statement

    Example:
        >>> ddl = generate_mcp_create_table_ddl(schema_metadata)
        >>> print(ddl)
        CREATE TABLE IF NOT EXISTS public.gmail_emails_user123 (
            email_id VARCHAR(255) PRIMARY KEY,
            ...
        );
    """

    table_name = schema_metadata["table_name"]
    schema_name = schema_metadata["schema_name"]
    columns = schema_metadata["columns"]
    primary_key = schema_metadata.get("primary_key", None)

    # Build column definitions
    column_defs = []
    for col in columns:
        col_name = col["name"]
        col_type = col["type"]
        nullable = col.get("nullable", True)
        default = col.get("default", None)

        # Build column definition
        col_def = f"    {col_name} {col_type}"

        # Add NOT NULL
        if not nullable:
            col_def += " NOT NULL"

        # Add DEFAULT
        if default:
            if default == "CURRENT_TIMESTAMP":
                col_def += " DEFAULT CURRENT_TIMESTAMP"
            elif default in ["true", "false"]:
                col_def += f" DEFAULT {default}"
            else:
                col_def += f" DEFAULT '{default}'"

        column_defs.append(col_def)

    # Add primary key constraint
    if primary_key:
        column_defs.append(f"    PRIMARY KEY ({primary_key})")

    # Build CREATE TABLE statement
    ddl = f"CREATE TABLE IF NOT EXISTS {schema_name}.{table_name} (\n"
    ddl += ",\n".join(column_defs)
    ddl += "\n);"

    # Add indexes
    if schema_metadata.get("indexes"):
        ddl += "\n\n-- Indexes\n"
        for idx in schema_metadata["indexes"]:
            idx_columns = ", ".join(idx["columns"])
            idx_name = f"idx_{table_name}_" + "_".join(idx["columns"])

            if idx.get("unique"):
                ddl += f"CREATE UNIQUE INDEX IF NOT EXISTS {idx_name} ON {schema_name}.{table_name} ({idx_columns});\n"
            else:
                ddl += f"CREATE INDEX IF NOT EXISTS {idx_name} ON {schema_name}.{table_name} ({idx_columns});\n"

    return ddl


# ============================================================================
# Test Function
# ============================================================================

async def test_mcp_schema_agent():
    """Test MCP schema agent with sample Gmail data"""

    print("\n" + "="*80)
    print("TESTING MCP SCHEMA AGENT (Gmail MVP)")
    print("="*80)

    # Sample Gmail API message
    sample_gmail_messages = [
        {
            "id": "18abc123def456",
            "threadId": "18abc123def456",
            "labelIds": ["INBOX", "UNREAD"],
            "snippet": "Hey, can you review the document?",
            "payload": {
                "headers": [
                    {"name": "From", "value": "bob@example.com"},
                    {"name": "To", "value": "alice@example.com"},
                    {"name": "Subject", "value": "Document Review"},
                    {"name": "Date", "value": "Thu, 10 Feb 2026 10:30:00 -0800"}
                ],
                "body": {
                    "data": "SGV5LCBjYW4geW91IHJldmlldyB0aGUgZG9jdW1lbnQ/"  # Base64
                }
            },
            "internalDate": "1739214600000"
        },
        {
            "id": "18xyz789ghi012",
            "threadId": "18xyz789ghi012",
            "labelIds": ["SENT"],
            "snippet": "Thanks for the update!",
            "payload": {
                "headers": [
                    {"name": "From", "value": "alice@example.com"},
                    {"name": "To", "value": "bob@example.com"},
                    {"name": "Subject", "value": "Re: Document Review"},
                    {"name": "Date", "value": "Thu, 10 Feb 2026 11:00:00 -0800"}
                ]
            },
            "internalDate": "1739216400000"
        }
    ]

    try:
        # Test schema inference
        schema_metadata = await infer_schema_from_gmail_data(
            gmail_messages=sample_gmail_messages,
            user_id="test_user_123"
        )

        print(f"\n[OK] Schema inferred successfully")
        print(f"  Table: {schema_metadata['table_name']}")
        print(f"  Provider: {schema_metadata['provider']}")
        print(f"  Columns: {len(schema_metadata['columns'])}")
        print(f"  Primary Key: {schema_metadata['primary_key']}")

        print(f"\n[Columns]")
        for col in schema_metadata['columns'][:8]:  # Show first 8
            print(f"  - {col['name']}: {col['type']}")
        print(f"  ... and {len(schema_metadata['columns']) - 8} more columns")

        # Test DDL generation
        ddl = generate_mcp_create_table_ddl(schema_metadata)

        print(f"\n[DDL Generated]")
        print(ddl)

        print(f"\n[OK] All tests passed!")

    except Exception as e:
        print(f"\n[FAIL] Error: {e}")
        import traceback
        traceback.print_exc()

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test the MCP schema agent"""
    import asyncio

    asyncio.run(test_mcp_schema_agent())
