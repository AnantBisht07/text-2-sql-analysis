#!/usr/bin/env python3
"""
Test different approaches to access GA Data API via ComposeIO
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
print("TESTING GA DATA API ACCESS VIA COMPOSEIO")
print("=" * 80)
print()

headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json"
}

# ============================================================================
# Approach 1: Check if ComposeIO has a token endpoint
# ============================================================================

print("[Approach 1] Check for OAuth token endpoint")
print("-" * 80)

endpoints_to_try = [
    f"{MCP_URL}/google_analytics/token",
    f"{MCP_URL}/google_analytics/credentials",
    f"{MCP_URL}/token/google_analytics",
    f"{MCP_URL}/api/integrations/google_analytics/token",
]

for endpoint in endpoints_to_try:
    print(f"Trying: {endpoint}")
    try:
        response = requests.get(endpoint, headers=headers, timeout=10)
        print(f"  Status: {response.status_code}")
        if response.status_code == 200:
            print(f"  SUCCESS! Found token endpoint")
            try:
                data = response.json()
                print(f"  Response keys: {list(data.keys())}")
                # Don't print actual token for security
                if 'access_token' in data:
                    print(f"  [OK] Has access_token field")
            except:
                print(f"  Response (first 200 chars): {response.text[:200]}")
            break
    except Exception as e:
        print(f"  Error: {e}")

print()

# ============================================================================
# Approach 2: Try to use ComposeIO as proxy for GA Data API
# ============================================================================

print("[Approach 2] Use ComposeIO to proxy GA Data API call")
print("-" * 80)

# Create a payload that asks ComposeIO to make the GA Data API call
ga_data_api_payload = {
    "dateRanges": [{"startDate": "7daysAgo", "endDate": "today"}],
    "dimensions": [{"name": "date"}],
    "metrics": [{"name": "sessions"}, {"name": "activeUsers"}],
    "limit": 10
}

# Try different ways to ask ComposeIO to proxy this
proxy_attempts = [
    # Attempt 1: Use execute with HTTP_REQUEST action (if exists)
    {
        "provider": "google_analytics",
        "action": "HTTP_REQUEST",
        "params": {
            "url": f"https://analyticsdata.googleapis.com/v1beta/properties/{PROPERTY_ID}:runReport",
            "method": "POST",
            "body": ga_data_api_payload
        }
    },
    # Attempt 2: Use a generic RUN_REPORT action
    {
        "provider": "google_analytics",
        "action": "RUN_REPORT",
        "params": ga_data_api_payload
    },
    # Attempt 3: Use GA4_RUN_REPORT action
    {
        "provider": "google_analytics",
        "action": "GA4_RUN_REPORT",
        "params": ga_data_api_payload
    },
]

for i, attempt in enumerate(proxy_attempts):
    print(f"\nAttempt {i+1}: action={attempt['action']}")
    try:
        response = requests.post(
            f"{MCP_URL}/api/tools/execute",
            headers=headers,
            json=attempt,
            timeout=15
        )
        print(f"  Status: {response.status_code}")

        if response.status_code == 200:
            try:
                data = response.json()
                print(f"  [SUCCESS] Got response!")
                print(json.dumps(data, indent=2)[:500])
                break
            except:
                print(f"  Response: {response.text[:300]}")
        else:
            print(f"  Response: {response.text[:200]}")
    except Exception as e:
        print(f"  Error: {e}")

print()

# ============================================================================
# Approach 3: Check ComposeIO documentation/schema
# ============================================================================

print("[Approach 3] Check available integrations and their capabilities")
print("-" * 80)

try:
    response = requests.get(f"{MCP_URL}/available", headers=headers, timeout=10)
    if response.status_code == 200:
        data = response.json()
        print(f"Available integrations: {len(data.get('integrations', []))}")

        # Look for google_analytics
        for integration in data.get('integrations', []):
            if 'google' in integration.get('name', '').lower():
                print(f"\nFound: {integration.get('name')}")
                print(f"  Capabilities: {integration.get('capabilities', [])}")
                print(f"  Actions: {integration.get('actions', [])[:5]}...")  # First 5 actions
except Exception as e:
    print(f"Error: {e}")

print()

# ============================================================================
# Summary
# ============================================================================

print("=" * 80)
print("SUMMARY")
print("=" * 80)
print()
print("To access GA Data API, we need one of:")
print("1. OAuth token from ComposeIO (to call GA API directly)")
print("2. ComposeIO proxy action (HTTP_REQUEST or similar)")
print("3. Custom MCP server action that calls GA Data API")
print()
print("Next steps:")
print("- If token endpoint exists: Use it to get OAuth token")
print("- If proxy exists: Use ComposeIO to forward requests")
print("- Otherwise: Use Direct GA API with separate authentication")
