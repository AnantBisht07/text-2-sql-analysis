"""
Schema Agent - CSV Schema Inference and Data Loading

This agent:
1. Analyzes CSV file structure
2. Infers SQL data types from pandas dtypes
3. Generates CREATE TABLE DDL statements
4. Loads data into Doltgres
5. Creates Dolt commits for version control

Phase 2: INJECTION Flow
"""

import os
import sys
import json
import pandas as pd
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
# Type Inference Utilities
# ============================================================================

def infer_sql_type(dtype: str, sample_values: pd.Series) -> str:
    """
    Infer SQL data type from pandas dtype and sample values.

    Args:
        dtype: Pandas dtype as string
        sample_values: Sample values from the column

    Returns:
        SQL type string (e.g., "INTEGER", "VARCHAR(255)", "BOOLEAN")

    Example:
        >>> infer_sql_type("int64", pd.Series([1, 2, 3]))
        'INTEGER'
        >>> infer_sql_type("object", pd.Series(["yes", "no", "yes"]))
        'BOOLEAN'
    """
    # Remove any null values for analysis
    sample_values = sample_values.dropna()

    if len(sample_values) == 0:
        return "VARCHAR(255)"  # Default for empty columns

    # Integer types
    if dtype in ['int64', 'int32', 'int16', 'int8']:
        return 'INTEGER'

    # Float types
    if dtype in ['float64', 'float32']:
        return 'NUMERIC'

    # Boolean types
    if dtype == 'bool':
        return 'BOOLEAN'

    # Datetime types
    if dtype in ['datetime64[ns]', 'datetime64']:
        return 'TIMESTAMP'

    # Object/string types - need more analysis
    if dtype == 'object':
        # Check for boolean-like values
        unique_values = sample_values.unique()
        unique_lower = [str(v).lower().strip() for v in unique_values if pd.notna(v)]

        # Boolean patterns
        bool_patterns = [
            {'yes', 'no'},
            {'true', 'false'},
            {'y', 'n'},
            {'1', '0'},
            {'t', 'f'}
        ]

        if set(unique_lower).issubset(bool_patterns[0]) or \
           set(unique_lower).issubset(bool_patterns[1]) or \
           set(unique_lower).issubset(bool_patterns[2]) or \
           set(unique_lower).issubset(bool_patterns[3]) or \
           set(unique_lower).issubset(bool_patterns[4]):
            return 'BOOLEAN'

        # Check if all values are numeric strings
        try:
            sample_values.astype(float)
            return 'NUMERIC'
        except (ValueError, TypeError):
            pass

        # Check for date strings
        try:
            pd.to_datetime(sample_values.head(10))
            return 'TIMESTAMP'
        except:
            pass

        # Default to VARCHAR with appropriate length
        max_length = sample_values.astype(str).str.len().max()
        # Round up to nearest 50, minimum 50, maximum 1000
        varchar_length = min(1000, max(50, ((max_length // 50) + 1) * 50))
        return f'VARCHAR({varchar_length})'

    # Default fallback
    return 'VARCHAR(255)'


def normalize_column_name(name: str) -> str:
    """
    Normalize column name for SQL compatibility.

    Args:
        name: Original column name

    Returns:
        Normalized column name (lowercase, underscores, no special chars)

    Example:
        >>> normalize_column_name("Customer Name")
        'customer_name'
        >>> normalize_column_name("Product-ID")
        'product_id'
    """
    import re

    # Convert to lowercase
    name = name.lower()

    # Replace spaces and hyphens with underscores
    name = re.sub(r'[\s\-]+', '_', name)

    # Remove special characters (keep only alphanumeric and underscore)
    name = re.sub(r'[^a-z0-9_]', '', name)

    # Remove leading/trailing underscores
    name = name.strip('_')

    # Ensure doesn't start with number
    if name[0].isdigit():
        name = f'col_{name}'

    return name


# ============================================================================
# Schema Inference
# ============================================================================

async def infer_schema_from_csv(
    file_path: str,
    table_name: Optional[str] = None,
    schema_name: str = "public"
) -> Dict[str, Any]:
    """
    Infer database schema from CSV file.

    Args:
        file_path: Path to CSV file
        table_name: Target table name (auto-generated if None)
        schema_name: Database schema name (default: "public")

    Returns:
        Dict with schema metadata:
        {
            "table_name": str,
            "schema_name": str,
            "columns": [{name, type, original_name}, ...],
            "row_count": int,
            "file_info": {...}
        }

    Example:
        >>> schema = await infer_schema_from_csv("marketing.csv")
        >>> print(schema["table_name"])
        'marketing'
        >>> print(schema["columns"][0])
        {'name': 'customer_id', 'type': 'INTEGER', 'original_name': 'Customer ID'}
    """
    logger.info(f"[Schema Agent] Starting schema inference: {file_path}")

    try:
        # Read CSV file
        df = pd.read_csv(file_path)
        row_count = len(df)

        logger.info(f"[Schema Agent] Loaded CSV: {row_count} rows, {len(df.columns)} columns")

        # Generate table name if not provided
        if not table_name:
            file_stem = Path(file_path).stem
            table_name = normalize_column_name(file_stem)

        logger.info(f"[Schema Agent] Target table: {schema_name}.{table_name}")

        # Infer column types
        columns = []
        for col in df.columns:
            normalized_name = normalize_column_name(col)
            dtype = str(df[col].dtype)
            sql_type = infer_sql_type(dtype, df[col])

            columns.append({
                "name": normalized_name,
                "type": sql_type,
                "original_name": col,
                "pandas_dtype": dtype
            })

            logger.info(f"  - {normalized_name}: {sql_type} (from {dtype})")

        # Build schema metadata
        schema_metadata = {
            "table_name": table_name,
            "schema_name": schema_name,
            "columns": columns,
            "row_count": row_count,
            "file_info": {
                "path": file_path,
                "filename": Path(file_path).name,
                "size_mb": Path(file_path).stat().st_size / (1024 * 1024),
                "inferred_at": datetime.now().isoformat()
            }
        }

        logger.info(f"[Schema Agent] Schema inference complete")
        return schema_metadata

    except Exception as e:
        logger.error(f"[Schema Agent] Schema inference failed: {e}", exc_info=True)
        raise


# ============================================================================
# DDL Generation
# ============================================================================

def generate_create_table_ddl(schema_metadata: Dict[str, Any]) -> str:
    """
    Generate CREATE TABLE DDL statement from schema metadata.

    Args:
        schema_metadata: Schema metadata from infer_schema_from_csv()

    Returns:
        CREATE TABLE DDL statement

    Example:
        >>> ddl = generate_create_table_ddl(schema_metadata)
        >>> print(ddl)
        CREATE TABLE IF NOT EXISTS public.marketing (
            customer_id INTEGER,
            customer_name VARCHAR(100),
            ...
        );
    """
    schema_name = schema_metadata["schema_name"]
    table_name = schema_metadata["table_name"]
    columns = schema_metadata["columns"]

    # Build column definitions
    column_defs = []
    for col in columns:
        column_defs.append(f'    {col["name"]} {col["type"]}')

    column_defs_str = ',\n'.join(column_defs)

    # Build full DDL
    ddl = f"""CREATE TABLE IF NOT EXISTS {schema_name}.{table_name} (
{column_defs_str}
);"""

    return ddl


# ============================================================================
# Main Schema Agent Function
# ============================================================================

async def process_csv_upload(
    file_path: str,
    table_name: Optional[str] = None,
    schema_name: str = "public",
    load_data: bool = True
) -> Dict[str, Any]:
    """
    Main Schema Agent function: Infer schema, generate DDL, optionally load data.

    This is the entry point called by the orchestrator for INJECTION flow.

    Args:
        file_path: Path to uploaded CSV file
        table_name: Target table name (auto-generated if None)
        schema_name: Database schema name
        load_data: Whether to load data (Phase 2 Step 3)

    Returns:
        Dict with processing result:
        {
            "status": "success" | "error",
            "schema_metadata": {...},
            "ddl": str,
            "data_loaded": bool,
            "rows_loaded": int,
            "message": str
        }

    Example:
        >>> result = await process_csv_upload("marketing.csv")
        >>> print(result["status"])
        'success'
        >>> print(result["rows_loaded"])
        1000
    """
    logger.info(f"[Schema Agent] Processing CSV upload: {file_path}")

    try:
        # Step 1: Infer schema
        schema_metadata = await infer_schema_from_csv(file_path, table_name, schema_name)

        # Step 2: Generate DDL
        ddl = generate_create_table_ddl(schema_metadata)

        logger.info(f"[Schema Agent] Generated DDL:\n{ddl}")

        # Step 3: Load data (if requested)
        # This will be implemented in Phase 2 Step 3 (Data Loader)
        rows_loaded = 0
        data_loaded = False

        if load_data:
            logger.info(f"[Schema Agent] Data loading not yet implemented (Phase 2 Step 3)")
            # TODO: Call data_loader.load_data(file_path, schema_metadata)

        # Build success response
        result = {
            "status": "success",
            "schema_metadata": schema_metadata,
            "ddl": ddl,
            "data_loaded": data_loaded,
            "rows_loaded": rows_loaded,
            "message": f"Schema inferred for table '{schema_name}.{schema_metadata['table_name']}' with {len(schema_metadata['columns'])} columns."
        }

        logger.info(f"[Schema Agent] Processing complete")
        return result

    except Exception as e:
        logger.error(f"[Schema Agent] Processing failed: {e}", exc_info=True)

        return {
            "status": "error",
            "error": str(e),
            "message": f"Failed to process CSV: {str(e)}"
        }


# ============================================================================
# Test Function
# ============================================================================

async def test_schema_agent():
    """Test the schema agent with a sample CSV"""
    import tempfile

    print("\n" + "="*80)
    print("TESTING SCHEMA AGENT")
    print("="*80)

    # Create a test CSV
    test_data = {
        "Customer ID": [1, 2, 3, 4, 5],
        "Customer Name": ["Alice", "Bob", "Charlie", "David", "Eve"],
        "Email": ["alice@example.com", "bob@example.com", "charlie@example.com", "david@example.com", "eve@example.com"],
        "Age": [25, 30, 35, 40, 45],
        "Premium": ["yes", "no", "yes", "no", "yes"],
        "Revenue": [100.50, 200.75, 150.25, 300.00, 250.50]
    }

    df = pd.DataFrame(test_data)

    # Save to temp file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, newline='') as f:
        df.to_csv(f.name, index=False)
        temp_file = f.name

    print(f"\nTest CSV created: {temp_file}")
    print(f"Rows: {len(df)}, Columns: {len(df.columns)}")

    # Test schema inference
    try:
        result = await process_csv_upload(
            file_path=temp_file,
            table_name="test_customers",
            load_data=False
        )

        print(f"\n[OK] Status: {result['status']}")
        print(f"[OK] Message: {result['message']}")
        print(f"\nGenerated DDL:")
        print(result['ddl'])

        print(f"\nColumn Mappings:")
        for col in result['schema_metadata']['columns']:
            print(f"  {col['original_name']:20} -> {col['name']:20} ({col['type']})")

    except Exception as e:
        print(f"\n[FAIL] Error: {e}")

    finally:
        # Clean up
        Path(temp_file).unlink()

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test the schema agent"""
    import asyncio

    asyncio.run(test_schema_agent())
