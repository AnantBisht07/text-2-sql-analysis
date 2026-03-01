#!/usr/bin/env python3
"""
Check if google_analytics provider supports Data API actions
"""
import sys
import json
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

from tools.compose_io_toolkit import ComposeIOToolkit

TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc3MDc5NzM1NCwiZXhwIjoxNzcwODgzNzU0LCJqdGkiOiJkNDY3Njc2YS0wMTllLTQzN2MtYTAyYi1lYWUzOWJlZDQ3MGMifQ.Cg_hPdhPOS_z68oeGVA1VjvjVGDhVpSvk2thQh7Wigg"

print("=" * 80)
print("CHECK GOOGLE_ANALYTICS PROVIDER ACTIONS")
print("=" * 80)
print()

toolkit = ComposeIOToolkit(access_token=TOKEN)

print("[Step 1] List all actions for 'google_analytics' provider")
print("-" * 80)

try:
    actions_result = toolkit.list_provider_actions("google_analytics", use_cache=False)

    # Parse if JSON string
    if isinstance(actions_result, str):
        actions_data = json.loads(actions_result)
    else:
        actions_data = actions_result

    # Extract actions list from response
    if isinstance(actions_data, dict):
        actions_list = actions_data.get('actions', [])
        # Each action is a dict with 'name' field
        actions = [a.get('name') or a.get('action') for a in actions_list if isinstance(a, dict)]
    elif isinstance(actions_data, list):
        actions = [a.get('name') or a.get('action') if isinstance(a, dict) else a for a in actions_data]
    else:
        actions = []

    print(f"Found {len(actions)} actions:")
    print()

    # Group actions by type
    admin_actions = []
    data_actions = []
    report_actions = []

    for action in actions:
        if not action:
            continue
        action_upper = action.upper()
        if 'REPORT' in action_upper or 'DATA' in action_upper or 'METRIC' in action_upper or 'QUERY' in action_upper:
            data_actions.append(action)
        elif 'RUN' in action_upper or 'GET' in action_upper or 'FETCH' in action_upper:
            report_actions.append(action)
        else:
            admin_actions.append(action)

    if admin_actions:
        print("Admin API Actions:")
        for action in admin_actions:
            print(f"  - {action}")
        print()

    if data_actions:
        print("Data API Actions (Reports/Metrics/Query):")
        for action in data_actions:
            print(f"  - {action}")
        print()

    if report_actions:
        print("Report/Fetch Actions:")
        for action in report_actions:
            print(f"  - {action}")
        print()

    # Test if Data API actions exist
    print()
    print("[Step 2] Test if Data API report actions exist")
    print("-" * 80)

    test_actions = [
        "GOOGLE_ANALYTICS_RUN_REPORT",
        "GOOGLE_ANALYTICS_GET_REPORT",
        "GA4_RUN_REPORT",
        "GA_RUN_REPORT"
    ]

    for test_action in test_actions:
        if test_action in actions or test_action.upper() in [a.upper() for a in actions if a]:
            print(f"  [OK] {test_action} - EXISTS")
        else:
            print(f"  [NO] {test_action} - NOT FOUND")

except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()

print()
print("=" * 80)
