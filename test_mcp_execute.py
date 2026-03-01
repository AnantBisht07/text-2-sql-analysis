#!/usr/bin/env python3
"""
Test MCP Gateway Execute Tool Endpoint
Tests actual email fetching via MCP Gateway
"""
import json
import requests

# Your token
TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc2OTUxNjA4MSwiZXhwIjoxNzY5NjAyNDgxLCJqdGkiOiI4MTcyMDJhYi01NWQ0LTQ4MmQtOGE5Ny0zZjBmZTQ2YmUzZDEifQ.y7MsSSs1hY6f_WjrRHNXX0sc-B__XLyVwHW5vW2FPzQ"

MCP_BASE_URL = "https://api.openanalyst.com/integrations"

print("="*80)
print("Testing MCP Gateway - Gmail Email Fetch")
print("="*80)

# Step 1: Check Gmail status
print("\n1. Checking Gmail Integration Status...")
status_url = f"{MCP_BASE_URL}/api/integrations/gmail/status"
headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json"
}

try:
    response = requests.get(status_url, headers=headers, timeout=10)
    print(f"Status Code: {response.status_code}")
    status_data = response.json()
    print(f"Response: {json.dumps(status_data, indent=2)}")

    if status_data.get("status") != "active":
        print("\n[ERROR] Gmail not connected!")
        exit(1)

    print("\n[OK] Gmail is connected!")

except Exception as e:
    print(f"[ERROR] {e}")
    exit(1)

# Step 2: Try to fetch emails using MCP execute endpoint
print("\n2. Fetching Emails via MCP Gateway...")
execute_url = f"{MCP_BASE_URL}/api/tools/execute"

# Gmail fetch emails action
payload = {
    "action": "GMAIL_FETCH_EMAILS",
    "params": {
        "max_results": 2,
        "label_ids": ["INBOX"]
    }
}

print(f"\nCalling: POST {execute_url}")
print(f"Payload: {json.dumps(payload, indent=2)}")

try:
    response = requests.post(
        execute_url,
        headers=headers,
        json=payload,
        timeout=30
    )

    print(f"\nStatus Code: {response.status_code}")

    if response.status_code == 200:
        data = response.json()
        print(f"\n[SUCCESS] Response:")
        print(json.dumps(data, indent=2))

        # Check if emails were returned
        if data.get("success"):
            result = data.get("result", {})
            result_data = result.get("data", {})
            response_data = result_data.get("response_data", {})
            messages = response_data.get("messages", [])

            print(f"\n{'='*80}")
            print(f"Found {len(messages)} emails")
            print(f"{'='*80}")

            if messages:
                print("\nEmails:")
                for i, msg in enumerate(messages, 1):
                    print(f"{i}. ID: {msg.get('id')}, ThreadID: {msg.get('threadId')}")
            else:
                print("\n[INFO] No emails in inbox")
        else:
            print(f"\n[ERROR] MCP returned success=False")
            print(f"Error: {data.get('error')}")
    else:
        print(f"\n[ERROR] Request failed")
        print(f"Response: {response.text}")

except Exception as e:
    print(f"\n[ERROR] {e}")

print(f"\n{'='*80}")
print("Test Complete")
print(f"{'='*80}")
