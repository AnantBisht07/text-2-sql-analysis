#!/usr/bin/env python3
"""
Test the discovered GA report actions with different provider mappings
"""
import sys
import json
import requests
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc3MDc5NzM1NCwiZXhwIjoxNzcwODgzNzU0LCJqdGkiOiJkNDY3Njc2YS0wMTllLTQzN2MtYTAyYi1lYWUzOWJlZDQ3MGMifQ.Cg_hPdhPOS_z68oeGVA1VjvjVGDhVpSvk2thQh7Wigg"
MCP_URL = "https://api.openanalyst.com/integrations"
PROPERTY_ID = "21729668"

print("=" * 80)
print("TESTING GA REPORT ACTIONS")
print("=" * 80)
print()

headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json"
}

# Report parameters based on ga4.md
report_params = {
    "property_id": PROPERTY_ID,
    "start_date": "7daysAgo",
    "end_date": "today",
    "metrics": "sessions,activeUsers",
    "dimensions": "date"
}

# Actions to test
actions_to_test = [
    "GA_RUN_REPORT",
    "GA_GET_REPORT",
    "GA4_RUN_REPORT",
    "GA4_GET_DATA"
]

# Providers to test (maybe google_analytics maps to ga/ga4)
providers_to_test = [
    "google_analytics",  # What we're connected to
    "ga",                # What the action expects?
    "ga4",               # Alternative?
]

for action in actions_to_test:
    print(f"\n[Testing] Action: {action}")
    print("-" * 80)

    for provider in providers_to_test:
        print(f"\n  Provider: {provider}")

        payload = {
            "provider": provider,
            "action": action,
            "params": report_params
        }

        try:
            response = requests.post(
                f"{MCP_URL}/api/tools/execute",
                headers=headers,
                json=payload,
                timeout=20
            )

            print(f"    Status: {response.status_code}")

            if response.status_code == 200:
                try:
                    data = response.json()

                    # Check if successful
                    if data.get("success") is True or ("error" not in str(data).lower() and "not connected" not in str(data).lower()):
                        print(f"    [SUCCESS] Got data!")
                        print(f"    Response keys: {list(data.keys())}")
                        print(f"    Response (first 500 chars):")
                        print(f"    {json.dumps(data, indent=2)[:500]}")
                        print()
                        print(f"    [WORKING COMBINATION]")
                        print(f"    Provider: {provider}")
                        print(f"    Action: {action}")
                        print(f"    Property ID: {PROPERTY_ID}")
                        print()
                        break  # Found working combination
                    else:
                        error_msg = data.get("error", str(data))
                        print(f"    Error: {error_msg[:100]}")
                except json.JSONDecodeError:
                    print(f"    Response (not JSON): {response.text[:200]}")
            else:
                print(f"    HTTP Error: {response.text[:200]}")

        except Exception as e:
            print(f"    Exception: {e}")

        # If this provider/action combo worked, don't test other providers
        # (Check if we should break)

    print()

print("=" * 80)
print("TEST COMPLETE")
print("=" * 80)
print()
print("If a working combination was found above, update compose_io_toolkit.py")
print("to map the action to the correct provider.")
