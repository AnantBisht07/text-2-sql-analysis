#!/usr/bin/env python3
"""
Test if GA authentication is set up (either via ComposeIO or direct)
"""
import sys
import os
import json
from pathlib import Path
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc3MDc5NzM1NCwiZXhwIjoxNzcwODgzNzU0LCJqdGkiOiJkNDY3Njc2YS0wMTllLTQzN2MtYTAyYi1lYWUzOWJlZDQ3MGMifQ.Cg_hPdhPOS_z68oeGVA1VjvjVGDhVpSvk2thQh7Wigg"

print("=" * 80)
print("GOOGLE ANALYTICS AUTHENTICATION STATUS")
print("=" * 80)
print()

# Check 1: ComposeIO connection
print("[Check 1] ComposeIO google_analytics connection")
print("-" * 80)

from tools.compose_io_toolkit import ComposeIOToolkit
toolkit = ComposeIOToolkit(access_token=TOKEN)

try:
    status = toolkit.check_integration_status("google_analytics")
    status_data = json.loads(status)
    print(f"Status: {status_data.get('status')}")
    print(f"Connected account: {status_data.get('email', 'unknown')}")
    print()

    if status_data.get('status') == 'active':
        print("[OK] ComposeIO google_analytics is connected")
        print("     BUT: Only has Admin API actions (no Data API report actions)")
    else:
        print("[NO] ComposeIO google_analytics not connected")
except Exception as e:
    print(f"[ERROR] {e}")

print()

# Check 2: Direct GA API token (ga_token.json)
print("[Check 2] Direct GA API authentication (ga_token.json)")
print("-" * 80)

ga_token_path = Path("ga_token.json")
ga_token_env = os.getenv("GA_TOKEN_JSON")

if ga_token_path.exists():
    print(f"[OK] ga_token.json found at: {ga_token_path.absolute()}")
    try:
        with open(ga_token_path, 'r') as f:
            token_data = json.load(f)
        print(f"     Token type: {token_data.get('type', 'unknown')}")
        print(f"     Client ID: {token_data.get('client_id', 'unknown')[:30]}...")
    except Exception as e:
        print(f"     [WARNING] Failed to read token: {e}")
elif ga_token_env:
    print("[OK] GA_TOKEN_JSON environment variable is set")
    print("     Token loaded from environment")
else:
    print("[NO] ga_token.json not found and GA_TOKEN_JSON env var not set")
    print()
    print("To set up Direct GA API authentication:")
    print("1. Get OAuth credentials from Google Cloud Console")
    print("2. Save as credentials.json")
    print("3. Run: python -c \"from tools.ga_toolkit import GoogleAnalyticsToolkit; t=GoogleAnalyticsToolkit(); t.connect_google_analytics()\"")
    print("4. This will create ga_token.json with refresh token")

print()

# Check 3: Test Direct GA API
print("[Check 3] Test Direct GA API (if ga_token.json exists)")
print("-" * 80)

if ga_token_path.exists() or ga_token_env:
    try:
        from tools.ga_toolkit import GoogleAnalyticsToolkit
        ga_toolkit = GoogleAnalyticsToolkit(property_id="21729668")

        # Try to check connection
        connection_status = ga_toolkit.check_ga_connection()
        status_data = json.loads(connection_status)

        if status_data.get('status') == 'connected':
            print("[OK] Direct GA API is working!")
            print(f"     Property ID: {status_data.get('property_id')}")
        elif status_data.get('status') == 'not_connected':
            print("[NO] GA not connected. Run connect_google_analytics()")
        else:
            print(f"[UNKNOWN] Status: {status_data}")

    except Exception as e:
        print(f"[ERROR] {e}")
        import traceback
        traceback.print_exc()
else:
    print("[SKIP] ga_token.json not found, skipping Direct GA API test")

print()
print("=" * 80)
print("SUMMARY")
print("=" * 80)
print()
print("Current situation:")
print("- ComposeIO google_analytics: Connected (Admin API only)")
print("- ComposeIO ga/ga4 providers: Not available")
print("- Direct GA API token: Check above")
print()
print("Recommended approach:")
print("1. Use Direct GA API (ga_toolkit.py) for now")
print("2. Set up ga_token.json if not already done")
print("3. This enables GA Data API access without needing ComposeIO")
print()
