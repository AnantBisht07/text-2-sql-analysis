"""
Data Loader - Generic CSV to Doltgres Data Loading

Uses raw SQL pattern (proven to work with Doltgres) from load_marketing_raw.py

This loader:
1. Creates table using DDL from Schema Agent
2. Loads data in batches (100 rows per batch)
3. Reports progress
4. Handles errors gracefully

Phase 2 Step 3: INJECTION Flow
"""

import os
import sys
import csv
import pandas as pd
import psycopg2
from typing import Dict, Any, Optional
from pathlib import Path
from dotenv import load_dotenv
from agno.utils.log import logger

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')


# ============================================================================
# SQL Utilities
# ============================================================================

def escape_sql_string(value: Any) -> str:
    """
    Escape single quotes for raw SQL INSERT statements.

    This is required because Doltgres has issues with parameterized queries.
    We use raw SQL with proper escaping instead.

    Args:
        value: Value to escape

    Returns:
        Escaped SQL string or 'NULL'

    Example:
        >>> escape_sql_string("O'Brien")
        "'O''Brien'"
        >>> escape_sql_string(None)
        'NULL'
        >>> escape_sql_string("")
        'NULL'
    """
    if value is None or value == '' or (isinstance(value, float) and pd.isna(value)):
        return 'NULL'

    # Convert to string and escape single quotes
    # In SQL, single quote is escaped by doubling it: ' -> ''
    return f"'{str(value).replace(chr(39), chr(39)+chr(39))}'"


def escape_sql_value(value: Any, sql_type: str) -> str:
    """
    Escape value based on SQL type.

    Args:
        value: Value to escape
        sql_type: SQL data type (e.g., 'INTEGER', 'VARCHAR(50)', 'BOOLEAN')

    Returns:
        Escaped value ready for raw SQL INSERT

    Example:
        >>> escape_sql_value(42, 'INTEGER')
        '42'
        >>> escape_sql_value('yes', 'BOOLEAN')
        'TRUE'
        >>> escape_sql_value('Alice', 'VARCHAR(50)')
        "'Alice'"
    """
    # Handle NULL values
    if value is None or value == '' or (isinstance(value, float) and pd.isna(value)):
        return 'NULL'

    # Handle by type
    sql_type_upper = sql_type.upper()

    # Numeric types (no quotes)
    if sql_type_upper in ['INTEGER', 'NUMERIC', 'FLOAT', 'REAL', 'DOUBLE PRECISION']:
        try:
            return str(value)
        except:
            return 'NULL'

    # Boolean type
    if sql_type_upper == 'BOOLEAN':
        # Convert yes/no, true/false, 1/0 to SQL boolean
        value_lower = str(value).lower().strip()
        if value_lower in ['yes', 'true', '1', 't', 'y']:
            return 'TRUE'
        elif value_lower in ['no', 'false', '0', 'f', 'n']:
            return 'FALSE'
        else:
            return 'NULL'

    # Timestamp/date types
    if 'TIMESTAMP' in sql_type_upper or 'DATE' in sql_type_upper:
        return escape_sql_string(value)

    # Default: String types (with quotes and escaping)
    return escape_sql_string(value)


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
# Data Loading
# ============================================================================

async def load_data(
    file_path: str,
    schema_metadata: Dict[str, Any],
    batch_size: int = 100
) -> Dict[str, Any]:
    """
    Load CSV data into Doltgres using raw SQL INSERT statements.

    This function follows the proven pattern from load_marketing_raw.py.

    Args:
        file_path: Path to CSV file
        schema_metadata: Schema metadata from Schema Agent
        batch_size: Number of rows per batch (default: 100)

    Returns:
        Dict with loading result:
        {
            "status": "success" | "error",
            "rows_loaded": int,
            "table_name": str,
            "message": str
        }

    Example:
        >>> result = await load_data("marketing.csv", schema_metadata)
        >>> print(result["rows_loaded"])
        1000
    """
    schema_name = schema_metadata["schema_name"]
    table_name = schema_metadata["table_name"]
    columns = schema_metadata["columns"]

    full_table_name = f"{schema_name}.{table_name}"

    logger.info(f"[Data Loader] Loading data into {full_table_name}")
    logger.info(f"[Data Loader] File: {file_path}")
    logger.info(f"[Data Loader] Batch size: {batch_size}")

    conn = None
    cursor = None

    try:
        # Step 1: Connect to database
        logger.info("[Data Loader] [1/4] Connecting to database...")
        conn = get_db_connection()
        conn.autocommit = False
        cursor = conn.cursor()
        logger.info("[Data Loader] Connected")

        # Step 2: Create schema if not exists
        logger.info(f"[Data Loader] [2/4] Creating schema {schema_name}...")
        cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {schema_name}")
        conn.commit()

        # Step 3: Create table
        logger.info(f"[Data Loader] [3/4] Creating table {full_table_name}...")

        # Generate DDL from schema_metadata
        # Import locally to avoid circular dependencies at module level
        import importlib.util
        spec = importlib.util.spec_from_file_location("schema_agent", Path(__file__).parent / "schema_agent.py")
        schema_agent_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(schema_agent_module)

        ddl = schema_agent_module.generate_create_table_ddl(schema_metadata)

        cursor.execute(ddl)
        conn.commit()
        logger.info("[Data Loader] Table created")

        # Check if table already has data
        cursor.execute(f"SELECT COUNT(*) FROM {full_table_name}")
        existing_count = cursor.fetchone()[0]

        if existing_count > 0:
            logger.warning(f"[Data Loader] Table already has {existing_count:,} rows")
            cursor.close()
            conn.close()

            return {
                "status": "skipped",
                "rows_loaded": existing_count,
                "table_name": full_table_name,
                "message": f"Table {full_table_name} already has {existing_count:,} rows. Skipped loading."
            }

        # Step 4: Load data
        logger.info("[Data Loader] [4/4] Loading data from CSV...")

        # Read CSV with pandas to handle different formats
        df = pd.read_csv(file_path)

        # Map original column names to normalized names
        column_mapping = {col["original_name"]: col["name"] for col in columns}

        # Rename columns in dataframe
        df = df.rename(columns=column_mapping)

        rows_loaded = 0
        batch = []

        # Build column list for INSERT statement
        column_names = [col["name"] for col in columns]
        column_names_str = ', '.join(column_names)

        # Process each row
        for idx, row in df.iterrows():
            # Build VALUES clause
            values = []
            for col in columns:
                col_name = col["name"]
                col_type = col["type"]
                value = row.get(col_name)

                escaped_value = escape_sql_value(value, col_type)
                values.append(escaped_value)

            values_str = ', '.join(values)

            # Build INSERT statement
            insert_sql = f"INSERT INTO {full_table_name} ({column_names_str}) VALUES ({values_str})"

            batch.append(insert_sql)

            # Execute batch when full
            if len(batch) >= batch_size:
                for sql in batch:
                    cursor.execute(sql)
                conn.commit()
                rows_loaded += len(batch)
                logger.info(f"[Data Loader] Progress: {rows_loaded:,} rows loaded...")
                batch = []

        # Execute remaining batch
        if batch:
            for sql in batch:
                cursor.execute(sql)
            conn.commit()
            rows_loaded += len(batch)

        logger.info(f"[Data Loader] Loaded {rows_loaded:,} rows")

        # Verify count
        cursor.execute(f"SELECT COUNT(*) FROM {full_table_name}")
        final_count = cursor.fetchone()[0]

        logger.info(f"[Data Loader] Verification: {final_count:,} rows in table")

        # Show sample
        logger.info("[Data Loader] Sample data (first 3 rows):")
        cursor.execute(f"SELECT * FROM {full_table_name} LIMIT 3")
        for row in cursor.fetchall():
            logger.info(f"  {row}")

        # Close connection
        cursor.close()
        conn.close()

        logger.info(f"[Data Loader] Loading complete: {final_count:,} rows")

        return {
            "status": "success",
            "rows_loaded": final_count,
            "table_name": full_table_name,
            "message": f"Successfully loaded {final_count:,} rows into {full_table_name}"
        }

    except Exception as e:
        logger.error(f"[Data Loader] Loading failed: {e}", exc_info=True)

        # Rollback on error
        if conn:
            conn.rollback()

        # Close connections
        if cursor:
            cursor.close()
        if conn:
            conn.close()

        return {
            "status": "error",
            "error": str(e),
            "table_name": full_table_name,
            "message": f"Failed to load data: {str(e)}"
        }


# ============================================================================
# Test Function
# ============================================================================

async def test_data_loader():
    """Test the data loader with a sample CSV"""
    import tempfile

    # Import directly to avoid circular dependencies
    sys.path.insert(0, str(Path(__file__).parent))
    import schema_agent

    print("\n" + "="*80)
    print("TESTING DATA LOADER")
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

    # Generate unique table name to avoid conflicts
    import time
    table_name = f"test_load_{int(time.time())}"

    try:
        # Step 1: Infer schema
        print("\n[1/2] Inferring schema...")
        schema_metadata = await schema_agent.infer_schema_from_csv(
            file_path=temp_file,
            table_name=table_name,
            schema_name="public"
        )
        print(f"[OK] Schema inferred: {len(schema_metadata['columns'])} columns")

        # Step 2: Load data
        print("\n[2/2] Loading data...")
        result = await load_data(
            file_path=temp_file,
            schema_metadata=schema_metadata,
            batch_size=100
        )

        print(f"\n[OK] Status: {result['status']}")
        print(f"[OK] Message: {result['message']}")
        print(f"[OK] Rows loaded: {result['rows_loaded']}")

        # Clean up: Drop test table
        try:
            print(f"\nCleaning up test table: {result['table_name']}")
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(f"DROP TABLE IF EXISTS {result['table_name']}")
            conn.commit()
            cursor.close()
            conn.close()
            print("[OK] Test table dropped")
        except Exception as e:
            print(f"[WARNING] Could not drop test table: {e}")

    except Exception as e:
        print(f"\n[FAIL] Error: {e}")
        import traceback
        traceback.print_exc()

    finally:
        # Clean up temp file
        Path(temp_file).unlink()

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test the data loader"""
    import asyncio

    asyncio.run(test_data_loader())
