#!/usr/bin/env python3
"""
Test Google Analytics Direct API Integration
"""
import sys
import os
import asyncio
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

from agents.new_sql.ga_data_fetcher import fetch_ga_reports_via_mcp, calculate_ga_time_window

async def test_ga_direct_api():
    """Test GA Direct API fetching with property ID 21729668"""

    print("=" * 80)
    print("TESTING GOOGLE ANALYTICS DIRECT API")
    print("=" * 80)
    print()

    # Property ID for 10x.in
    property_id = "21729668"

    # Calculate 7-day time window for testing
    time_window = calculate_ga_time_window(days=7)

    print(f"Property ID: {property_id}")
    print(f"Website: 10x.in")
    print(f"Time window: {time_window['start_date']} to {time_window['end_date']}")
    print()

    # Test fetch (access_token not used for direct API, but keeping for compatibility)
    print("[Test] Fetching GA4 report via Direct API...")
    print("-" * 80)

    result = await fetch_ga_reports_via_mcp(
        access_token="not_used_for_direct_api",
        user_id="test_user",
        metrics="activeUsers,sessions,screenPageViews",
        dimensions="date,source,deviceCategory",
        time_window=time_window,
        property_id=property_id,
        max_rows=100
    )

    print(f"Status: {result['status']}")
    print(f"Rows fetched: {result['count']}")

    if result['status'] == 'success':
        print()
        print("[SUCCESS] GA Direct API working!")
        print()
        print(f"Metrics: {', '.join(result['metrics'])}")
        print(f"Dimensions: {', '.join(result['dimensions'])}")
        print(f"Truncated: {result.get('truncated', False)}")
        print()

        if result['count'] > 0:
            print("Sample rows (first 3):")
            for i, row in enumerate(result['rows'][:3]):
                print(f"  Row {i+1}: {row}")
    else:
        print()
        print(f"[ERROR] {result.get('message', 'Unknown error')}")

        if result.get('needs_connection'):
            print()
            print("ACTION REQUIRED:")
            print(result.get('instructions', 'Please connect Google Analytics'))

    print()
    print("=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(test_ga_direct_api())
