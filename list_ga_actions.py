#!/usr/bin/env python3
"""
List available actions for google_analytics provider
"""
import sys
import json
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

from tools.compose_io_toolkit import ComposeIOToolkit

TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc3MDc5NzM1NCwiZXhwIjoxNzcwODgzNzU0LCJqdGkiOiJkNDY3Njc2YS0wMTllLTQzN2MtYTAyYi1lYWUzOWJlZDQ3MGMifQ.Cg_hPdhPOS_z68oeGVA1VjvjVGDhVpSvk2thQh7Wigg"

toolkit = ComposeIOToolkit(access_token=TOKEN)

print("=" * 80)
print("LISTING ACTIONS FOR GOOGLE_ANALYTICS")
print("=" * 80)
print()

result = toolkit.list_provider_actions("google_analytics", use_cache=False)

print("Result:")
print(result)
print()

# Try to parse as JSON
try:
    data = json.loads(result)
    print("=" * 80)
    print("PARSED ACTIONS:")
    print("=" * 80)
    print(json.dumps(data, indent=2))
except:
    print("(Could not parse as JSON)")
