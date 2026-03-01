#!/usr/bin/env python3
"""
Test complete GA data flow: Fetch → Transform → Load
"""
import sys
import os
import asyncio
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc3MDc5NzM1NCwiZXhwIjoxNzcwODgzNzU0LCJqdGkiOiJkNDY3Njc2YS0wMTllLTQzN2MtYTAyYi1lYWUzOWJlZDQ3MGMifQ.Cg_hPdhPOS_z68oeGVA1VjvjVGDhVpSvk2thQh7Wigg"
USER_ID = "test_user_123"
PROPERTY_ID = "21729668"

async def main():
    print("=" * 80)
    print("TESTING COMPLETE GA DATA FLOW")
    print("=" * 80)
    print()

    # Step 1: Fetch GA data
    print("[Step 1] Fetching GA data (last 7 days)...")
    print("-" * 80)

    from agents.new_sql.ga_data_fetcher import fetch_ga_reports_via_mcp, calculate_ga_time_window

    time_window = calculate_ga_time_window(days=7)
    print(f"Time window: {time_window['start_date']} to {time_window['end_date']}")
    print()

    fetch_result = await fetch_ga_reports_via_mcp(
        access_token=TOKEN,
        user_id=USER_ID,
        metrics="activeUsers,sessions,screenPageViews",
        dimensions="date,deviceCategory",
        time_window=time_window,
        property_id=PROPERTY_ID,
        max_rows=50
    )

    if fetch_result['status'] == 'success':
        print(f"[OK] Fetched {fetch_result['count']} rows")
        print()

        # Show sample row
        if fetch_result['rows']:
            print("Sample row:")
            print(f"  {fetch_result['rows'][0]}")
            print()
    else:
        print(f"[ERROR] Fetch failed: {fetch_result.get('message')}")
        if fetch_result.get('needs_connection'):
            print()
            print("Follow instructions to connect GA")
        return

    # Step 2: Infer schema
    print("[Step 2] Inferring schema from GA data...")
    print("-" * 80)

    from agents.new_sql.ga_schema_agent import infer_schema_from_ga_data

    schema_metadata = await infer_schema_from_ga_data(
        ga_rows=fetch_result['rows'],
        user_id=USER_ID,
        metrics=fetch_result['metrics'],
        dimensions=fetch_result['dimensions'],
        table_name=f"ga_report_{USER_ID}"
    )

    print(f"[OK] Schema inferred")
    print(f"  Table: {schema_metadata['table_name']}")
    print(f"  Columns: {len(schema_metadata['columns'])}")
    print(f"  Primary key: {schema_metadata['primary_key']}")
    print()

    # Step 3: Load data into Doltgres
    print("[Step 3] Loading data into Doltgres...")
    print("-" * 80)

    from agents.new_sql.ga_data_loader import load_ga_data_to_doltgres

    load_result = await load_ga_data_to_doltgres(
        rows=fetch_result['rows'],
        schema_metadata=schema_metadata,
        batch_size=100,
        use_upsert=True
    )

    if load_result['status'] == 'success':
        print(f"[OK] Loaded {load_result['rows_loaded']} rows")
        print(f"  Table: {load_result['table_name']}")
        print(f"  Failed: {load_result['rows_failed']}")
    else:
        print(f"[ERROR] Load failed: {load_result.get('message')}")
        print(f"  Error: {load_result.get('error')}")

    print()
    print("=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)
    print()

    if fetch_result['status'] == 'success' and load_result['status'] == 'success':
        print("[SUCCESS] Complete GA flow working!")
        print()
        print(f"GA data loaded into table: {load_result['table_name']}")
        print("You can now query it with natural language:")
        print('  "Show me sessions by device category"')
        print('  "What is total active users?"')
    else:
        print("[FAILED] GA flow had errors - check logs above")

if __name__ == "__main__":
    asyncio.run(main())
