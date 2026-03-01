#!/usr/bin/env python3
"""
Test what the available ComposeIO Google Analytics actions can do
"""
import sys
import json
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

from tools.compose_io_toolkit import ComposeIOToolkit

# Your access token
TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc3MDc5NzM1NCwiZXhwIjoxNzcwODgzNzU0LCJqdGkiOiJkNDY3Njc2YS0wMTllLTQzN2MtYTAyYi1lYWUzOWJlZDQ3MGMifQ.Cg_hPdhPOS_z68oeGVA1VjvjVGDhVpSvk2thQh7Wigg"

print("=" * 80)
print("TESTING COMPOSEIO GOOGLE ANALYTICS ACTIONS")
print("=" * 80)
print()

toolkit = ComposeIOToolkit(access_token=TOKEN)

# Available actions based on list_ga_actions.py output:
# 1. GOOGLE_ANALYTICS_LIST_ACCOUNTS
# 2. GOOGLE_ANALYTICS_GET_ACCOUNT
# 3. GOOGLE_ANALYTICS_LIST_AUDIENCES
# 4. GOOGLE_ANALYTICS_CREATE_EXPANDED_DATA_SET

print("[Test 1] GOOGLE_ANALYTICS_LIST_ACCOUNTS")
print("-" * 80)
try:
    result = toolkit.execute_action(
        action="GOOGLE_ANALYTICS_LIST_ACCOUNTS",
        params=json.dumps({})
    )
    print("Result:")
    try:
        parsed = json.loads(result)
        print(json.dumps(parsed, indent=2))
    except:
        print(result)
except Exception as e:
    print(f"Error: {e}")
print()

print("[Test 2] GOOGLE_ANALYTICS_GET_ACCOUNT (with property 21729668)")
print("-" * 80)
try:
    result = toolkit.execute_action(
        action="GOOGLE_ANALYTICS_GET_ACCOUNT",
        params=json.dumps({"property_id": "21729668"})
    )
    print("Result:")
    try:
        parsed = json.loads(result)
        print(json.dumps(parsed, indent=2))
    except:
        print(result)
except Exception as e:
    print(f"Error: {e}")
print()

print("[Test 3] GOOGLE_ANALYTICS_GET_ACCOUNT (with account_id)")
print("-" * 80)
try:
    # Try with different param names
    for param_name in ["account_id", "accountId", "account", "name"]:
        print(f"  Trying param: {param_name}")
        try:
            result = toolkit.execute_action(
                action="GOOGLE_ANALYTICS_GET_ACCOUNT",
                params=json.dumps({param_name: "21729668"})
            )
            if "error" not in result.lower() and "failed" not in result.lower():
                print(f"  SUCCESS with {param_name}:")
                try:
                    parsed = json.loads(result)
                    print(json.dumps(parsed, indent=2)[:500])
                except:
                    print(result[:500])
                break
        except Exception as e:
            print(f"    Error: {e}")
except Exception as e:
    print(f"Error: {e}")
print()

print("[Test 4] GOOGLE_ANALYTICS_LIST_AUDIENCES")
print("-" * 80)
try:
    result = toolkit.execute_action(
        action="GOOGLE_ANALYTICS_LIST_AUDIENCES",
        params=json.dumps({})
    )
    print("Result:")
    try:
        parsed = json.loads(result)
        print(json.dumps(parsed, indent=2))
    except:
        print(result)
except Exception as e:
    print(f"Error: {e}")
print()

print("[Test 5] GOOGLE_ANALYTICS_LIST_AUDIENCES (with property_id)")
print("-" * 80)
try:
    result = toolkit.execute_action(
        action="GOOGLE_ANALYTICS_LIST_AUDIENCES",
        params=json.dumps({"property_id": "21729668"})
    )
    print("Result:")
    try:
        parsed = json.loads(result)
        print(json.dumps(parsed, indent=2))
    except:
        print(result[:1000])
except Exception as e:
    print(f"Error: {e}")
print()

print("=" * 80)
print("TEST COMPLETE")
print("=" * 80)
print()
print("Summary:")
print("These are the ONLY actions available in ComposeIO for Google Analytics.")
print("If you need report data (pageviews, sessions, users), we may need to:")
print("  1. Use Direct GA API (ga_toolkit.py) alongside ComposeIO")
print("  2. OR request ComposeIO to add report-fetching actions")
