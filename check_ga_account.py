#!/usr/bin/env python3
"""
Check which Google account is authenticated and what properties it has access to
"""
import sys
import json
from pathlib import Path
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

print("=" * 80)
print("CHECK GA AUTHENTICATED ACCOUNT & PROPERTIES")
print("=" * 80)
print()

# Check 1: See what's in ga_token.json
print("[Check 1] Token file information")
print("-" * 80)

token_path = Path("ga_token.json")
if token_path.exists():
    try:
        with open(token_path, 'r') as f:
            token_data = json.load(f)

        print(f"Token file: {token_path.absolute()}")
        print(f"Client ID: {token_data.get('client_id', 'unknown')}")

        # Try to extract email if available
        if 'token' in token_data:
            print(f"Token type: OAuth token found")
        if 'refresh_token' in token_data:
            print(f"Refresh token: Available")

        print()
    except Exception as e:
        print(f"Error reading token: {e}")
        print()
else:
    print("ga_token.json not found!")
    print()

# Check 2: List accessible properties
print("[Check 2] List all GA4 properties you have access to")
print("-" * 80)
print()

try:
    from tools.ga_toolkit import GoogleAnalyticsToolkit

    # Create toolkit
    ga = GoogleAnalyticsToolkit(property_id="21729668")

    print("Attempting to list accounts and properties...")
    print()

    # Try to get account info
    try:
        from google.analytics.admin_v1beta import AnalyticsAdminServiceClient
        from google.oauth2.credentials import Credentials
        import os

        # Load credentials
        token_json = os.getenv("GA_TOKEN_JSON")
        if token_json:
            token_data = json.loads(token_json)
        else:
            with open("ga_token.json", 'r') as f:
                token_data = json.load(f)

        # Create credentials
        SCOPES = ["https://www.googleapis.com/auth/analytics.readonly"]
        creds = Credentials.from_authorized_user_info(token_data, SCOPES)

        # Try Admin API to list accounts
        try:
            admin_client = AnalyticsAdminServiceClient(credentials=creds)

            print("Available GA4 accounts and properties:")
            print()

            accounts = admin_client.list_accounts()
            for account in accounts:
                print(f"Account: {account.name} - {account.display_name}")

                # List properties for this account
                try:
                    properties = admin_client.list_properties(filter=f"parent:{account.name}")
                    for prop in properties:
                        print(f"  Property: {prop.name}")
                        print(f"    Display Name: {prop.display_name}")
                        # Extract property ID from name (format: properties/12345)
                        prop_id = prop.name.split('/')[-1] if '/' in prop.name else prop.name
                        print(f"    Property ID: {prop_id}")

                        if prop_id == "21729668":
                            print(f"    *** THIS IS THE TARGET PROPERTY! ***")
                        print()
                except Exception as e:
                    print(f"  Could not list properties: {e}")
                print()
        except Exception as e:
            print(f"Could not list accounts: {e}")
            print()
            print("Note: Admin API access may not be available with current scopes")

    except ImportError:
        print("Admin API not available (google-analytics-admin not installed)")
        print()

    # Check 3: Try to access property 21729668 directly
    print("[Check 3] Test direct access to property 21729668")
    print("-" * 80)
    print()

    result = ga.check_ga_connection()
    result_data = json.loads(result)

    if result_data.get('status') == 'connected':
        print("[OK] Connection check passed")
        print(f"Property ID: {result_data.get('property_id')}")
        print()
        print("But fetch still fails with 403...")
        print("This means authentication works but permissions are missing")
    else:
        print(f"[FAIL] Connection check failed: {result_data}")

except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()

print()
print("=" * 80)
print("SOLUTION")
print("=" * 80)
print()
print("The authenticated Google account doesn't have access to property 21729668.")
print()
print("To fix this, you need to:")
print()
print("1. Go to Google Analytics 4 admin console:")
print("   https://analytics.google.com/analytics/web/")
print()
print("2. Select property: 10x.in (Property ID: 21729668)")
print()
print("3. Go to: Admin → Property → Property Access Management")
print()
print("4. Add the Google account you authenticated with")
print("   Grant at least 'Viewer' role")
print()
print("5. OR re-authenticate with an account that already has access:")
print("   python reauth_google_analytics.py")
print()
print("Common issue: Authenticated with personal account but property")
print("is owned by organization account (e.g., deepak.c@openanalyst.com)")
