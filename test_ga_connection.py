#!/usr/bin/env python3
"""
Test Google Analytics connection link retrieval
"""
import sys
import json
import os
from dotenv import load_dotenv

sys.path.insert(0, '.')

# Load .env file
load_dotenv('.env')

from tools.compose_io_toolkit import ComposeIOToolkit

# Your access token
TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc3MDc5NzM1NCwiZXhwIjoxNzcwODgzNzU0LCJqdGkiOiJkNDY3Njc2YS0wMTllLTQzN2MtYTAyYi1lYWUzOWJlZDQ3MGMifQ.Cg_hPdhPOS_z68oeGVA1VjvjVGDhVpSvk2thQh7Wigg"

print("=" * 80)
print("TESTING GOOGLE ANALYTICS CONNECTION LINK")
print("=" * 80)
print()

toolkit = ComposeIOToolkit(access_token=TOKEN)

# Provider names to test
provider_names = [
    "google_analytics",
    "ga4",
    "google_analytics_4",
    "googleanalytics4",
    "googleanalytics",
    "analytics",
    "ga"
]

print(f"Testing {len(provider_names)} provider names...")
print()

for provider_name in provider_names:
    print(f"[Test] Provider: {provider_name}")
    print("-" * 80)

    # Test 1: Check integration status
    try:
        status_result = toolkit.check_integration_status(provider_name)
        print(f"Status check result:")

        # Try to parse as JSON
        try:
            status_data = json.loads(status_result)
            print(json.dumps(status_data, indent=2))
        except:
            print(status_result)
    except Exception as e:
        print(f"Status check error: {e}")

    print()

    # Test 2: Get connect link
    try:
        link_result = toolkit.get_connect_link(provider_name)
        print(f"Connect link result:")
        print(link_result)

        # Check if we got a valid URL (not an error message)
        if link_result and "http" in link_result.lower() and "error" not in link_result.lower() and "network" not in link_result.lower():
            print()
            print("[SUCCESS] Got connection link!")
            print(f"Working provider name: {provider_name}")
            print()
    except Exception as e:
        print(f"Connect link error: {e}")

    print()
    print()

print("=" * 80)
print("TEST COMPLETE")
print("=" * 80)
