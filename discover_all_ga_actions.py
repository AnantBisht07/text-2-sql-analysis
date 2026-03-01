#!/usr/bin/env python3
"""
Comprehensive discovery of ALL Google Analytics related actions in ComposeIO
"""
import sys
import json
import requests
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc3MDc5NzM1NCwiZXhwIjoxNzcwODgzNzU0LCJqdGkiOiJkNDY3Njc2YS0wMTllLTQzN2MtYTAyYi1lYWUzOWJlZDQ3MGMifQ.Cg_hPdhPOS_z68oeGVA1VjvjVGDhVpSvk2thQh7Wigg"
MCP_URL = "https://api.openanalyst.com/integrations"

print("=" * 80)
print("DISCOVERING ALL GOOGLE ANALYTICS ACTIONS")
print("=" * 80)
print()

headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json"
}

# Try different action list endpoints
action_endpoints = [
    f"{MCP_URL}/api/tools/google_analytics/actions",
    f"{MCP_URL}/tools/google_analytics/actions",
    f"{MCP_URL}/google_analytics/actions",
    f"{MCP_URL}/api/actions/google_analytics",
    f"{MCP_URL}/actions?provider=google_analytics",
]

print("[Step 1] Trying different action list endpoints...")
print("-" * 80)

for endpoint in action_endpoints:
    print(f"\nTrying: {endpoint}")
    try:
        response = requests.get(endpoint, headers=headers, timeout=10)
        print(f"Status: {response.status_code}")

        if response.status_code == 200:
            try:
                data = response.json()
                print(f"[SUCCESS] Got JSON response!")

                # Check different response formats
                if isinstance(data, dict):
                    if 'actions' in data:
                        actions = data['actions']
                        print(f"\nFound {len(actions)} actions:")
                        for action in actions[:20]:  # Show first 20
                            if isinstance(action, dict):
                                print(f"  - {action.get('name', action.get('action', 'Unknown'))}")
                            else:
                                print(f"  - {action}")
                        if len(actions) > 20:
                            print(f"  ... and {len(actions) - 20} more")
                    else:
                        print(f"Response keys: {list(data.keys())}")
                elif isinstance(data, list):
                    print(f"Found {len(data)} actions:")
                    for action in data[:20]:
                        if isinstance(action, dict):
                            print(f"  - {action.get('name', action.get('action', 'Unknown'))}")
                        else:
                            print(f"  - {action}")

                # If we found actions, stop searching
                if data:
                    break

            except json.JSONDecodeError:
                print(f"Not JSON. Response (first 200 chars): {response.text[:200]}")
        else:
            print(f"Error response (first 200 chars): {response.text[:200]}")

    except Exception as e:
        print(f"Error: {e}")

print()

# ============================================================================
# Try brute-force testing common action names
# ============================================================================

print("\n[Step 2] Testing common GA Data API action names...")
print("-" * 80)

# Based on ga4.md, try these action names
potential_actions = [
    # From ga4.md documentation
    "GOOGLE_ANALYTICS_RUN_REPORT",
    "GOOGLE_ANALYTICS_RUN_REALTIME_REPORT",
    "GOOGLE_ANALYTICS_GET_REPORT",
    "GOOGLE_ANALYTICS_QUERY",

    # Variations
    "GA_RUN_REPORT",
    "GA_GET_REPORT",
    "GA4_RUN_REPORT",
    "GA4_GET_DATA",

    # Data API specific
    "GOOGLE_ANALYTICS_DATA_RUN_REPORT",
    "GOOGLE_ANALYTICS_DATA_API_REPORT",

    # Maybe they use different naming
    "GOOGLE_ANALYTICS_FETCH_ANALYTICS",
    "GOOGLE_ANALYTICS_GET_METRICS",
]

print(f"Testing {len(potential_actions)} potential action names...")
print()

working_actions = []

for action in potential_actions:
    payload = {
        "provider": "google_analytics",
        "action": action,
        "params": {
            "property_id": "21729668",
            "start_date": "7daysAgo",
            "end_date": "today"
        }
    }

    try:
        response = requests.post(
            f"{MCP_URL}/api/tools/execute",
            headers=headers,
            json=payload,
            timeout=10
        )

        result_text = response.text

        # Check if action exists (not "action not found" or "not connected")
        if response.status_code == 200:
            if "action not found" not in result_text.lower() and \
               "invalid action" not in result_text.lower() and \
               "does not have google connected" not in result_text.lower():

                print(f"[FOUND] {action}")
                print(f"  Response (first 300 chars): {result_text[:300]}")
                working_actions.append(action)

    except Exception as e:
        pass  # Skip errors

print()

if working_actions:
    print(f"\n[SUCCESS] Found {len(working_actions)} working actions:")
    for action in working_actions:
        print(f"  ✓ {action}")
else:
    print("\n[NO LUCK] No additional data API actions found")

print()
print("=" * 80)
print("DISCOVERY COMPLETE")
print("=" * 80)
