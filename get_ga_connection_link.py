#!/usr/bin/env python3
"""
Get OAuth connection link for GA/GA4 Data API provider
"""
import sys
import json
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

from tools.compose_io_toolkit import ComposeIOToolkit

TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc3MDc5NzM1NCwiZXhwIjoxNzcwODgzNzU0LCJqdGkiOiJkNDY3Njc2YS0wMTllLTQzN2MtYTAyYi1lYWUzOWJlZDQ3MGMifQ.Cg_hPdhPOS_z68oeGVA1VjvjVGDhVpSvk2thQh7Wigg"

print("=" * 80)
print("GET GA/GA4 DATA API CONNECTION LINK")
print("=" * 80)
print()

toolkit = ComposeIOToolkit(access_token=TOKEN)

# Try different provider names
providers_to_try = ["ga", "ga4", "google_analytics_data"]

for provider_name in providers_to_try:
    print(f"Trying provider: '{provider_name}'")
    try:
        connect_link = toolkit.get_connect_link(provider_name)
        print(f"  [SUCCESS] Connection link obtained!")
        print()
        print(f"  {connect_link}")
        print()
        print(f"  Open this URL in your browser to connect {provider_name} provider")
        print(f"  Sign in with deepak.c@openanalyst.com (or the account with GA access)")
        print()
        break
    except Exception as e:
        print(f"  [FAILED] {str(e)[:100]}")
        print()

print("=" * 80)
print()
print("After connecting, re-run test_ga_report_actions.py to verify")
print("The actions GA4_RUN_REPORT or GA_RUN_REPORT should work after connection")
