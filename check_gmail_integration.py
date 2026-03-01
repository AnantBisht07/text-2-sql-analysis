#!/usr/bin/env python3
"""
Check Gmail integration status via ComposeIO MCP Gateway
"""
import requests
import json
import sys

if len(sys.argv) < 2:
    print("Usage: python check_gmail_integration.py <access_token>")
    sys.exit(1)

token = sys.argv[1]
mcp_url = "https://api.openanalyst.com/integrations"

print("=" * 60)
print("CHECKING GMAIL INTEGRATION STATUS")
print("=" * 60)
print()

# Test 1: Check if Gmail is connected
print("[Step 1] Checking Gmail connection status...")
try:
    response = requests.get(
        f"{mcp_url}/api/integrations/gmail/status",
        headers={
            "Authorization": f"Bearer {token}",
            "x-auth-source": "desktop",
            "Content-Type": "application/json"
        },
        timeout=10
    )

    print(f"Status Code: {response.status_code}")
    print(f"Response Headers: {dict(response.headers)}")
    print()

    if response.status_code == 200:
        data = response.json()
        print("[OK] Gmail Status Response:")
        print(json.dumps(data, indent=2))
    else:
        print(f"[ERROR] Error Response:")
        print(response.text[:500])  # First 500 chars

except Exception as e:
    print(f"[FAIL] Request failed: {e}")

print()
print("=" * 60)

# Test 2: List all connected integrations
print("[Step 2] Listing all connected integrations...")
try:
    response = requests.get(
        f"{mcp_url}/api/integrations/connected",
        headers={
            "Authorization": f"Bearer {token}",
            "x-auth-source": "desktop",
            "Content-Type": "application/json"
        },
        timeout=10
    )

    print(f"Status Code: {response.status_code}")
    print()

    if response.status_code == 200:
        data = response.json()
        print("[OK] Connected Integrations:")
        print(json.dumps(data, indent=2))
    else:
        print(f"[ERROR] Error Response:")
        print(response.text[:500])

except Exception as e:
    print(f"[FAIL] Request failed: {e}")

print()
print("=" * 60)
print("COMPLETE")
print("=" * 60)
