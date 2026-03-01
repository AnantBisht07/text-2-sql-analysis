#!/usr/bin/env python3
"""
Test GOOGLE_ANALYTICS actions with provider="google" instead of "google_analytics"
"""
import sys
import json
import requests
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

# Your access token
TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc3MDc5NzM1NCwiZXhwIjoxNzcwODgzNzU0LCJqdGkiOiJkNDY3Njc2YS0wMTllLTQzN2MtYTAyYi1lYWUzOWJlZDQ3MGMifQ.Cg_hPdhPOS_z68oeGVA1VjvjVGDhVpSvk2thQh7Wigg"

MCP_URL = "https://api.openanalyst.com/integrations"

print("=" * 80)
print("TESTING PROVIDER VARIATIONS FOR GOOGLE_ANALYTICS ACTIONS")
print("=" * 80)
print()

headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json"
}

# Test different provider values
providers_to_test = ["google", "google_analytics", "googleanalytics", "analytics"]

for provider in providers_to_test:
    print(f"[Test] Provider: {provider}")
    print("-" * 80)

    payload = {
        "provider": provider,
        "action": "GOOGLE_ANALYTICS_LIST_ACCOUNTS",
        "params": {}
    }

    try:
        response = requests.post(
            f"{MCP_URL}/execute",
            headers=headers,
            json=payload,
            timeout=15
        )

        print(f"Status Code: {response.status_code}")
        print(f"Response:")

        try:
            result = response.json()
            print(json.dumps(result, indent=2)[:500])
        except:
            print(response.text[:500])

        if response.status_code == 200 and "error" not in response.text.lower():
            print()
            print(f"[SUCCESS] Provider '{provider}' works!")
            break

    except Exception as e:
        print(f"Error: {e}")

    print()

print("=" * 80)
print("TEST COMPLETE")
print("=" * 80)
