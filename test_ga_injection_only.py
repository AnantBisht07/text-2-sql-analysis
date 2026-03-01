#!/usr/bin/env python3
"""
Test GA data injection (loading) only - without SQL query execution
This verifies the core GA integration: fetch → schema → load → Doltgres
"""
import sys
import asyncio
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc3MDc5NzM1NCwiZXhwIjoxNzcwODgzNzU0LCJqdGkiOiJkNDY3Njc2YS0wMTllLTQzN2MtYTAyYi1lYWUzOWJlZDQ3MGMifQ.Cg_hPdhPOS_z68oeGVA1VjvjVGDhVpSvk2thQh7Wigg"
SESSION_ID = "test_ga_injection_456"

async def main():
    print("=" * 80)
    print("TESTING GA INJECTION (Data Loading Only)")
    print("=" * 80)
    print()

    from agents.new_sql.ga_data_fetcher import fetch_ga_reports_via_mcp, calculate_ga_time_window
    from agents.new_sql.ga_schema_agent import infer_schema_from_ga_data
    from agents.new_sql.ga_data_loader import load_ga_data_to_doltgres
    import os

    # Test: Load GA data for last 7 days
    print("Step 1: Calculate time window (7 days)")
    time_window = calculate_ga_time_window(days=7)
    print(f"  GA4 format: {time_window['start_date']} to {time_window['end_date']}")
    print()

    print("Step 2: Fetch GA data")
    property_id = os.getenv("GA_PROPERTY_ID", "521729668")
    print(f"  Property ID: {property_id}")

    result = await fetch_ga_reports_via_mcp(
        access_token=TOKEN,
        user_id=SESSION_ID,
        property_id=property_id,
        time_window=time_window
    )

    if result['status'] != 'success':
        print(f"  [FAIL] Fetch failed: {result.get('message')}")
        return

    rows = result['rows']
    print(f"  [OK] Fetched {len(rows)} rows")
    print()

    print("Step 3: Infer schema")
    table_name = f"ga_report_{SESSION_ID}"

    # Extract metrics and dimensions from the data
    if rows:
        sample_row = rows[0]
        all_keys = list(sample_row.keys())
        # Dimensions: date, sessionSource, sessionMedium, deviceCategory
        dimensions = [k for k in ['date', 'sessionSource', 'sessionMedium', 'deviceCategory'] if k in all_keys]
        # Metrics: everything else that's not a dimension
        metrics = [k for k in all_keys if k not in dimensions]
    else:
        dimensions = []
        metrics = []

    schema_metadata = await infer_schema_from_ga_data(
        ga_rows=rows,
        user_id=SESSION_ID,
        metrics=metrics,
        dimensions=dimensions,
        table_name=table_name
    )
    print(f"  Table: {schema_metadata['table_name']}")
    print(f"  Columns: {len(schema_metadata['columns'])}")
    print(f"  Primary Key: {schema_metadata['primary_key']}")
    print()

    print("Step 4: Load into Doltgres")
    load_result = await load_ga_data_to_doltgres(
        rows=rows,
        schema_metadata=schema_metadata,
        use_upsert=True
    )

    if load_result['status'] != 'success':
        print(f"  [FAIL] Load failed: {load_result.get('message')}")
        return

    print(f"  [OK] Loaded {load_result['rows_loaded']} rows")
    print(f"  [OK] Failed: {load_result['rows_failed']} rows")
    print()

    print("=" * 80)
    print("GA INJECTION TEST COMPLETE")
    print("=" * 80)
    print()
    print(f"[SUCCESS] GA data successfully loaded into Doltgres!")
    print(f"  Table: {table_name}")
    print(f"  Rows: {load_result['rows_loaded']}")
    print()
    print("You can now query this data with SQL tools or pgAdmin")

if __name__ == "__main__":
    asyncio.run(main())
