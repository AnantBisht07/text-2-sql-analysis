"""
GA Schema Agent - Dynamic Schema Inference from GA4 Report Data

This agent infers database schemas from GA4 report data with:
- Composite primary key from dimension columns
- Dynamic column types based on metric/dimension names
- DDL generation with composite PRIMARY KEY constraint
- Metadata columns (last_synced_at, created_at)

Mirrors mcp_schema_agent.py (Gmail) adapted for GA4.
"""

import os
import sys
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
# Type Inference for GA4 Columns
# ============================================================================

# Dimensions that should be DATE type
DATE_DIMENSIONS = {"date", "dateHour", "dateHourMinute", "firstSessionDate"}

# Metrics that should be INTEGER
INTEGER_METRICS = {
    "activeUsers", "newUsers", "totalUsers", "sessions",
    "screenPageViews", "conversions", "eventCount",
    "crashFreeUsersRate", "dauPerMau", "wauPerMau"
}

# Metrics that should be DOUBLE PRECISION (float)
FLOAT_METRICS = {
    "bounceRate", "engagementRate", "averageSessionDuration",
    "sessionsPerUser", "screenPageViewsPerSession",
    "userEngagementDuration", "eventsPerSession",
    "engagedSessions", "totalRevenue", "purchaseRevenue"
}


def infer_column_type(column_name: str, is_dimension: bool, sample_values: List = None) -> str:
    """
    Infer the PostgreSQL column type for a GA4 column.

    Args:
        column_name: The GA4 metric or dimension name
        is_dimension: Whether this is a dimension (True) or metric (False)
        sample_values: Optional sample values for type inference

    Returns:
        PostgreSQL column type string
    """

    if is_dimension:
        if column_name in DATE_DIMENSIONS:
            return "DATE"
        return "VARCHAR(255)"
    else:
        # Metric
        if column_name in INTEGER_METRICS:
            return "INTEGER"
        if column_name in FLOAT_METRICS:
            return "DOUBLE PRECISION"

        # Try to infer from sample values
        if sample_values:
            has_float = any("." in str(v) for v in sample_values if v is not None)
            if has_float:
                return "DOUBLE PRECISION"

        # Default: numeric metrics are integers unless floating point
        return "INTEGER"


# ============================================================================
# GA4 Schema Inference
# ============================================================================

async def infer_schema_from_ga_data(
    ga_rows: List[Dict[str, Any]],
    user_id: str,
    metrics: List[str],
    dimensions: List[str],
    table_name: Optional[str] = None,
    schema_name: str = "public"
) -> Dict[str, Any]:
    """
    Infer database schema from GA4 report data.

    Creates a schema with:
    - Dimension columns as composite primary key
    - Metric columns with appropriate numeric types
    - Metadata columns (last_synced_at, created_at)

    Args:
        ga_rows: List of flattened GA4 row dicts from ga_data_fetcher
        user_id: User ID for table naming
        metrics: List of metric names
        dimensions: List of dimension names
        table_name: Optional custom table name
        schema_name: Database schema (default: "public")

    Returns:
        Schema metadata dict:
        {
            "table_name": "ga_report_user123",
            "schema_name": "public",
            "columns": [...],
            "primary_key": ["date", "source", "medium", "deviceCategory"],
            "provider": "google_analytics",
            "property_id": "...",
            "metrics": [...],
            "dimensions": [...]
        }
    """

    logger.info(f"[GA Schema] Inferring schema from {len(ga_rows)} rows")
    logger.info(f"[GA Schema] Dimensions: {dimensions}")
    logger.info(f"[GA Schema] Metrics: {metrics}")

    # Generate table name
    if not table_name:
        safe_user_id = str(user_id).replace("-", "_").replace("@", "_")[:20]
        table_name = f"ga_report_{safe_user_id}"

    # Build column list
    columns = []

    # Add dimension columns first (these form the composite PK)
    for dim in dimensions:
        safe_name = dim.lower()

        # Gather sample values for type inference
        sample_values = [row.get(dim) for row in ga_rows[:20] if row.get(dim)]

        col_type = infer_column_type(dim, is_dimension=True, sample_values=sample_values)

        columns.append({
            "name": safe_name,
            "type": col_type,
            "nullable": False,
            "is_dimension": True,
            "original_name": dim
        })

    # Add metric columns
    for metric in metrics:
        safe_name = metric.lower()

        # Gather sample values
        sample_values = [row.get(metric) for row in ga_rows[:20] if row.get(metric) is not None]

        col_type = infer_column_type(metric, is_dimension=False, sample_values=sample_values)

        columns.append({
            "name": safe_name,
            "type": col_type,
            "nullable": True,
            "is_dimension": False,
            "original_name": metric
        })

    # Add metadata columns
    # DOLTGRES COMPATIBILITY: Use TIMESTAMP instead of TIMESTAMP WITH TIME ZONE
    # Doltgres has limited support for WITH TIME ZONE - using plain TIMESTAMP for compatibility
    columns.extend([
        {
            "name": "last_synced_at",
            "type": "TIMESTAMP",  # Changed from TIMESTAMP WITH TIME ZONE for Doltgres
            "nullable": True,
            "is_dimension": False,
            "original_name": "last_synced_at"
        },
        {
            "name": "created_at",
            "type": "TIMESTAMP",  # Changed from TIMESTAMP WITH TIME ZONE for Doltgres
            "nullable": True,
            "is_dimension": False,
            "original_name": "created_at"
        }
    ])

    # Composite primary key = all dimension columns
    primary_key = [dim.lower() for dim in dimensions]

    schema_metadata = {
        "table_name": table_name,
        "schema_name": schema_name,
        "columns": columns,
        "primary_key": primary_key,
        "provider": "google_analytics",
        "metrics": metrics,
        "dimensions": dimensions,
        "row_count_sample": len(ga_rows),
        "inferred_at": datetime.now(timezone.utc).isoformat()
    }

    logger.info(f"[GA Schema] Inferred schema: {table_name}")
    logger.info(f"[GA Schema] Columns: {len(columns)}")
    logger.info(f"[GA Schema] Primary key: {primary_key}")

    return schema_metadata


# ============================================================================
# DDL Generation for GA4 Schemas
# ============================================================================

def generate_ga_create_table_ddl(schema_metadata: Dict[str, Any]) -> str:
    """
    Generate CREATE TABLE DDL from GA4 schema metadata.

    Creates table with composite PRIMARY KEY from dimension columns.

    Args:
        schema_metadata: Schema metadata from infer_schema_from_ga_data()

    Returns:
        SQL CREATE TABLE statement

    Example:
        >>> ddl = generate_ga_create_table_ddl(schema_metadata)
        >>> print(ddl)
        CREATE TABLE IF NOT EXISTS public.ga_report_user123 (
            date DATE NOT NULL,
            source VARCHAR(255) NOT NULL,
            ...
            PRIMARY KEY (date, source, medium, devicecategory)
        );
    """

    table_name = schema_metadata["table_name"]
    schema_name = schema_metadata.get("schema_name", "public")
    columns = schema_metadata["columns"]
    primary_key = schema_metadata["primary_key"]

    full_table_name = f"{schema_name}.{table_name}"

    # Build column definitions
    col_defs = []
    for col in columns:
        nullable = "" if col.get("nullable", True) else " NOT NULL"
        col_defs.append(f"    {col['name']} {col['type']}{nullable}")

    # Add composite primary key constraint
    pk_columns = ", ".join(primary_key)
    col_defs.append(f"    PRIMARY KEY ({pk_columns})")

    columns_sql = ",\n".join(col_defs)

    ddl = f"""CREATE TABLE IF NOT EXISTS {full_table_name} (
{columns_sql}
)"""

    logger.info(f"[GA Schema] Generated DDL for {full_table_name}")
    return ddl


# ============================================================================
# Test Function
# ============================================================================

async def test_ga_schema_agent():
    """Test GA schema agent with sample GA4 data"""

    print("\n" + "="*80)
    print("TESTING GA SCHEMA AGENT (Google Analytics 4)")
    print("="*80)

    # Sample GA4 rows (flattened format from ga_data_fetcher)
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
        },
        {
            "date": "20260209",
            "source": "google",
            "medium": "cpc",
            "deviceCategory": "tablet",
            "activeUsers": 30,
            "sessions": 45,
            "screenPageViews": 120
        }
    ]

    metrics = ["activeUsers", "sessions", "screenPageViews"]
    dimensions = ["date", "source", "medium", "deviceCategory"]

    # Test 1: Schema inference
    print("\n[Test 1] Schema Inference")
    schema = await infer_schema_from_ga_data(
        ga_rows=sample_rows,
        user_id="test_user_123",
        metrics=metrics,
        dimensions=dimensions
    )
    print(f"  Table: {schema['table_name']}")
    print(f"  Columns: {len(schema['columns'])}")
    print(f"  Primary key: {schema['primary_key']}")
    print(f"  Provider: {schema['provider']}")

    assert schema['table_name'] == 'ga_report_test_user_123'
    assert len(schema['primary_key']) == 4
    assert schema['primary_key'] == ['date', 'source', 'medium', 'devicecategory']
    print("  [OK] Schema inferred correctly")

    # Test 2: Column types
    print("\n[Test 2] Column Type Inference")
    for col in schema['columns']:
        print(f"  {col['name']}: {col['type']} (nullable={col['nullable']})")

    # Verify types
    col_map = {c['name']: c for c in schema['columns']}
    assert col_map['date']['type'] == 'DATE'
    assert col_map['source']['type'] == 'VARCHAR(255)'
    assert col_map['activeusers']['type'] == 'INTEGER'
    assert col_map['last_synced_at']['type'] == 'TIMESTAMP'  # Doltgres-compatible
    print("  [OK] Column types correct")

    # Test 3: DDL generation
    print("\n[Test 3] DDL Generation")
    ddl = generate_ga_create_table_ddl(schema)
    print(f"  DDL:\n{ddl}")

    assert "PRIMARY KEY" in ddl
    assert "date, source, medium, devicecategory" in ddl
    print("  [OK] DDL generated with composite primary key")

    print("\n[Summary]")
    print("  ✅ Schema inference from GA4 data")
    print("  ✅ Column type inference (DATE, VARCHAR, INTEGER)")
    print("  ✅ Composite primary key from dimensions")
    print("  ✅ DDL generation with PRIMARY KEY constraint")
    print("  ✅ Metadata columns (last_synced_at, created_at)")

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test the GA schema agent"""
    import asyncio

    asyncio.run(test_ga_schema_agent())
