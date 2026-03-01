#!/usr/bin/env python3
"""
Re-authenticate Google Analytics with the correct account
This will delete old ga_token.json and start fresh OAuth flow
"""
import sys
import os
from pathlib import Path
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

PROPERTY_ID = "21729668"  # 10x.in website

print("=" * 80)
print("GOOGLE ANALYTICS RE-AUTHENTICATION")
print("=" * 80)
print()

print("This script will:")
print("1. Delete the old ga_token.json (if exists)")
print("2. Start fresh OAuth authentication flow")
print("3. Open browser for you to sign in with Google")
print("4. Save new token to ga_token.json")
print()

input("Press ENTER to continue...")
print()

# Step 1: Delete old token
ga_token_path = Path("ga_token.json")
if ga_token_path.exists():
    print("[Step 1] Deleting old ga_token.json...")
    ga_token_path.unlink()
    print("  [OK] Old token deleted")
else:
    print("[Step 1] No existing token found")

print()

# Step 2: Start authentication
print("[Step 2] Starting OAuth authentication...")
print()
print("IMPORTANT INSTRUCTIONS:")
print("-" * 80)
print("1. Browser will open with Google sign-in page")
print("2. Sign in with the account that has access to 10x.in GA property")
print("   (This should be deepak.c@openanalyst.com or similar)")
print("3. Click 'Allow' to grant Analytics Read-Only permission")
print("4. You'll see a success message")
print("5. Return to this terminal")
print()
print("-" * 80)
print()

input("Press ENTER when ready to open browser...")
print()

try:
    from tools.ga_toolkit import GoogleAnalyticsToolkit

    toolkit = GoogleAnalyticsToolkit(property_id=PROPERTY_ID)
    result = toolkit.connect_google_analytics()

    print()
    print("=" * 80)
    print("AUTHENTICATION RESULT")
    print("=" * 80)
    print()
    print(result)
    print()

    # Step 3: Verify connection
    print("[Step 3] Verifying connection to property 21729668...")
    print()

    import json
    status_result = toolkit.check_ga_connection()
    status_data = json.loads(status_result)

    if status_data.get('status') == 'connected':
        print("[SUCCESS] Authentication successful!")
        print()
        print(f"  Property ID: {status_data.get('property_id')}")
        print(f"  Token saved: ga_token.json")
        print()
        print("You can now run:")
        print("  python test_ga_full_flow.py")
        print()
        print("Or test via orchestrator with:")
        print('  "Load GA data for last 7 days"')
    else:
        print("[WARNING] Authentication completed but connection check failed")
        print()
        print("Status:", status_data)
        print()
        print("Possible issues:")
        print("- Wrong Google account (doesn't have access to property 21729668)")
        print("- Property ID incorrect")
        print("- GA4 not set up for this property")

except Exception as e:
    print()
    print("[ERROR] Authentication failed!")
    print()
    print(f"Error: {e}")
    print()
    import traceback
    traceback.print_exc()
    print()
    print("Troubleshooting:")
    print("1. Make sure credentials.json exists in this directory")
    print("2. Check that credentials.json is from Google Cloud Console")
    print("3. Verify Analytics API is enabled in Google Cloud project")

print()
print("=" * 80)
