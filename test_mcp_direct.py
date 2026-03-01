#!/usr/bin/env python3
"""
Direct test of MCP Gateway with detailed error reporting
This mimics exactly what ComposeIOToolkit does
"""
import requests
import json
import sys

if len(sys.argv) < 2:
    print("Usage: python test_mcp_direct.py <access_token>")
    sys.exit(1)

token = sys.argv[1]
mcp_url = "https://api.openanalyst.com/integrations"

print("=" * 60)
print("TESTING MCP GATEWAY DIRECTLY")
print("=" * 60)
print()
print(f"Token (last 12 chars): ...{token[-12:]}")
print(f"MCP Gateway URL: {mcp_url}")
print()

# Test: Execute Gmail tool to fetch emails
print("[TEST] Executing GMAIL_FETCH_EMAILS action...")
print()

payload = {
    "provider": "gmail",
    "action": "GMAIL_FETCH_EMAILS",
    "params": {
        "max_results": 5,
        "query": "in:inbox",
        "fields": ["id", "from", "subject", "date", "snippet"]
    }
}

print("Request Payload:")
print(json.dumps(payload, indent=2))
print()

headers = {
    "Authorization": f"Bearer {token}",
    "x-auth-source": "desktop",
    "Content-Type": "application/json"
}

print("Request Headers:")
for key, value in headers.items():
    if key == "Authorization":
        print(f"  {key}: Bearer ...{token[-12:]}")
    else:
        print(f"  {key}: {value}")
print()

try:
    print("Sending request...")
    response = requests.post(
        f"{mcp_url}/api/tools/execute",
        headers=headers,
        json=payload,
        timeout=30
    )

    print()
    print("=" * 60)
    print("RESPONSE")
    print("=" * 60)
    print(f"Status Code: {response.status_code}")
    print(f"Content-Type: {response.headers.get('Content-Type')}")
    print()

    # Check if response is JSON or HTML
    content_type = response.headers.get('Content-Type', '')

    if 'application/json' in content_type:
        print("[OK] Received JSON response:")
        try:
            data = response.json()
            print(json.dumps(data, indent=2))
        except Exception as e:
            print(f"Failed to parse JSON: {e}")
            print("Raw response:")
            print(response.text[:1000])
    else:
        print("[ERROR] Received NON-JSON response (likely HTML error page):")
        print()
        print("Content-Type:", content_type)
        print()
        print("Response text (first 500 chars):")
        print(response.text[:500])
        print()

        # Try to identify the error
        if response.status_code == 401:
            print("[DIAGNOSIS] 401 Unauthorized")
            print("   - Token is invalid, expired, or malformed")
            print("   - Get a fresh token from OpenAnalyst Web")
        elif response.status_code == 403:
            print("[DIAGNOSIS] 403 Forbidden")
            print("   - Token is valid but user lacks permission")
            print("   - Gmail may not be connected for this user")
        elif response.status_code == 404:
            print("[DIAGNOSIS] 404 Not Found")
            print("   - MCP endpoint URL may be wrong")
            print("   - Check MCP_SERVER_URL configuration")
        elif response.status_code == 500:
            print("[DIAGNOSIS] 500 Internal Server Error")
            print("   - ComposeIO gateway error")
            print("   - Check ComposeIO logs")

except requests.Timeout:
    print("[ERROR] REQUEST TIMEOUT (30 seconds)")
    print("   - MCP Gateway not responding")

except requests.ConnectionError as e:
    print(f"[ERROR] CONNECTION ERROR: {e}")
    print("   - Cannot reach MCP Gateway")
    print("   - Check network connectivity")

except Exception as e:
    print(f"[ERROR] UNEXPECTED ERROR: {e}")

print()
print("=" * 60)
print("TEST COMPLETE")
print("=" * 60)
