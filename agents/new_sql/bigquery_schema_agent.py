"""
BigQuery Schema Agent - Dynamic Schema Inference from SQL Query Results

This agent infers database schemas from BigQuery query results with:
- Dynamic type mapping (BigQuery types -> Postgres types)
- DDL generation
- Metadata columns (last_synced_at, created_at)
"""

import os
import sys
from typing import Dict, Any, List, Optional
from pathlib import Path
from datetime import datetime, timezone
from agno.utils.log import logger

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))


# ============================================================================
# Type Inference for BigQuery Columns
# ============================================================================

def infer_bq_column_type(sample_values: List[Any]) -> str:
    """
    Infer the PostgreSQL column type for a BigQuery column based on sample values.

    Args:
        sample_values: List of sample values from the column

    Returns:
        PostgreSQL column type string
    """
    if not sample_values:
        return "TEXT" # Default fallback

    # Check for integers
    if all(isinstance(v, int) for v in sample_values if v is not None):
        return "BIGINT"

    # Check for floats
    if any(isinstance(v, float) for v in sample_values if v is not None):
        return "DOUBLE PRECISION"

    # Check for booleans
    if any(isinstance(v, bool) for v in sample_values if v is not None):
        return "BOOLEAN"

    # Check for dates/timestamps strings?
    # BigQuery often returns dates as strings "YYYY-MM-DD" or timestamps "YYYY-MM-DD HH:MM:SS"
    # Simple heuristic: try to parse first non-null value
    first_val = next((v for v in sample_values if v is not None), None)
    if isinstance(first_val, str):
        # YYYY-MM-DD
        if len(first_val) == 10 and first_val[4] == '-' and first_val[7] == '-':
            try:
                datetime.strptime(first_val, "%Y-%m-%d")
                return "DATE"
            except ValueError:
                pass
        
        # timestamp check (rough)
        # DOLTGRES COMPATIBILITY: Use TIMESTAMP instead of TIMESTAMP WITH TIME ZONE
        if "T" in first_val or ("-" in first_val and ":" in first_val):
             return "TIMESTAMP"

    # Default to TEXT for everything else (strings, complex types dump as strings)
    return "TEXT"


# ============================================================================
# BigQuery Schema Inference
# ============================================================================

async def infer_schema_from_bigquery_data(
    bq_rows: List[Dict[str, Any]],
    user_id: str,
    table_name: Optional[str] = None,
    schema_name: str = "public"
) -> Dict[str, Any]:
    """
    Infer database schema from BigQuery results.

    Creates a schema with:
    - Inferred column types
    - Metadata columns (last_synced_at, created_at)
    
    Args:
        bq_rows: List of row dicts from bigquery_data_fetcher
        user_id: User ID for table naming
        table_name: Optional custom table name
        schema_name: Database schema (default: "public")

    Returns:
        Schema metadata dict:
        {
            "table_name": "bq_query_result_user123_...",
            "schema_name": "public",
            "columns": [...],
            "primary_key": [], # BigQuery results don't have inherent PKs unless specified
            "provider": "googlebigquery"
        }
    """
    
    # Generate unique table name if not provided
    if not table_name:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_user_id = str(user_id).replace("-", "_").replace("@", "_")[:10]
        table_name = f"bq_result_{safe_user_id}_{timestamp}"

    logger.info(f"[BQ Schema] Inferring schema for {table_name} from {len(bq_rows)} rows")

    if not bq_rows:
        return {
             "table_name": table_name,
             "columns": [],
             "primary_key": [],
             "provider": "googlebigquery"
        }

    # Extract column names from first row
    column_names = list(bq_rows[0].keys())
    
    columns = []
    
    for col_name in column_names:
        # Gather samples (limit to 20 for speed)
        sample_values = [row.get(col_name) for row in bq_rows[:20]]
        col_type = infer_bq_column_type(sample_values)
        
        columns.append({
            "name": col_name.lower().replace(" ", "_"), # Normalize column name
            "original_name": col_name,
            "type": col_type,
            "nullable": True
        })

    # Add metadata columns
    # DOLTGRES COMPATIBILITY: Use TIMESTAMP instead of TIMESTAMP WITH TIME ZONE
    columns.extend([
        {
            "name": "last_synced_at",
            "type": "TIMESTAMP",  # Changed from TIMESTAMP WITH TIME ZONE for Doltgres
            "nullable": True,
            "original_name": "last_synced_at"
        },
        {
            "name": "created_at",
            "type": "TIMESTAMP",  # Changed from TIMESTAMP WITH TIME ZONE for Doltgres
            "nullable": True,
            "original_name": "created_at"
        }
    ])

    schema_metadata = {
        "table_name": table_name,
        "schema_name": schema_name,
        "columns": columns,
        "primary_key": [], # No implicit PK for ad-hoc BigQuery results
        "provider": "googlebigquery",
        "row_count_sample": len(bq_rows),
        "inferred_at": datetime.now(timezone.utc).isoformat()
    }

    logger.info(f"[BQ Schema] Inferred schema: {table_name} with {len(columns)} columns")
    return schema_metadata


# ============================================================================
# DDL Generation
# ============================================================================

def generate_bq_create_table_ddl(schema_metadata: Dict[str, Any]) -> str:
    """
    Generate CREATE TABLE DDL from BigQuery schema metadata.
    """
    table_name = schema_metadata["table_name"]
    schema_name = schema_metadata.get("schema_name", "public")
    columns = schema_metadata["columns"]
    
    full_table_name = f"{schema_name}.{table_name}"

    col_defs = []
    for col in columns:
        col_defs.append(f"    {col['name']} {col['type']}")

    columns_sql = ",\n".join(col_defs)

    ddl = f"""CREATE TABLE IF NOT EXISTS {full_table_name} (
{columns_sql}
)"""

    logger.info(f"[BQ Schema] Generated DDL for {full_table_name}")
    return ddl

# ============================================================================
# Test Function
# ============================================================================

async def test_bq_schema_agent():
    print("Testing BQ Schema Agent...")
    rows = [{"id": 1, "name": "Alice", "active": True}, {"id": 2, "name": "Bob", "active": False}]
    schema = await infer_schema_from_bigquery_data(rows, "user_test", "test_table")
    print(f"Schema: {schema}")
    print(f"DDL: {generate_bq_create_table_ddl(schema)}")

if __name__ == "__main__":
    import asyncio
    asyncio.run(test_bq_schema_agent())
