#!/usr/bin/env python3
"""
List all available ComposeIO providers to find the correct GA Data API provider name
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
print("LIST ALL COMPOSEIO PROVIDERS")
print("=" * 80)
print()

headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json"
}

# Try different endpoints to list providers
endpoints = [
    f"{MCP_URL}/available",
    f"{MCP_URL}/api/tools/available",
    f"{MCP_URL}/providers",
    f"{MCP_URL}/api/providers",
]

for endpoint in endpoints:
    print(f"Trying: {endpoint}")
    try:
        response = requests.get(endpoint, headers=headers, timeout=10)
        print(f"  Status: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            print(f"  [SUCCESS] Got providers list!")
            print()

            # Try to find provider list in response
            providers = None
            if isinstance(data, dict):
                providers = data.get('providers') or data.get('integrations') or data.get('tools')
            elif isinstance(data, list):
                providers = data

            if providers:
                print(f"Found {len(providers)} providers:")
                print()

                # Look for Google-related providers
                google_providers = []
                for provider in providers:
                    if isinstance(provider, dict):
                        name = provider.get('name') or provider.get('provider') or provider.get('id')
                        if name and 'google' in name.lower() or 'ga' in name.lower():
                            google_providers.append(provider)
                            print(f"  [GOOGLE] {name}")
                            print(f"    Status: {provider.get('status', 'unknown')}")
                            print(f"    Connected: {provider.get('connected', 'unknown')}")
                            if provider.get('actions'):
                                print(f"    Actions: {len(provider['actions'])}")
                            print()

                if not google_providers:
                    print("  No Google-related providers found")
                    print()
                    print("  All providers:")
                    for provider in providers[:20]:
                        if isinstance(provider, dict):
                            print(f"    - {provider.get('name') or provider.get('provider') or provider.get('id')}")
                        else:
                            print(f"    - {provider}")

                break
            else:
                print(f"  Response keys: {data.keys() if isinstance(data, dict) else 'list'}")
        else:
            print(f"  Error: {response.text[:200]}")

        print()
    except Exception as e:
        print(f"  Exception: {e}")
        print()

print("=" * 80)
