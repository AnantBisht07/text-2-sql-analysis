#!/usr/bin/env python3
"""
Check which GA4 properties the current credentials have access to
"""
import sys
import os
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

from tools.ga_toolkit import GoogleAnalyticsToolkit
from google.analytics.admin_v1beta import AnalyticsAdminServiceClient
from google.analytics.admin_v1beta.types import ListAccountsRequest, ListPropertiesRequest

def check_ga_properties():
    """List GA4 accounts and properties accessible with current credentials"""

    print("=" * 80)
    print("CHECKING GOOGLE ANALYTICS PROPERTIES")
    print("=" * 80)
    print()

    # Create toolkit to get credentials
    ga_toolkit = GoogleAnalyticsToolkit()

    # Load credentials
    creds = ga_toolkit._load_or_refresh_credentials()

    if not creds:
        print("[ERROR] No GA credentials found!")
        print("Please run connect_google_analytics() to authenticate.")
        return

    print("[OK] GA credentials loaded successfully")
    print()

    try:
        # Create Admin API client
        admin_client = AnalyticsAdminServiceClient(credentials=creds)

        # List accounts
        print("[Step 1] Listing GA4 Accounts...")
        print("-" * 80)

        accounts = admin_client.list_accounts()
        account_list = list(accounts)

        if not account_list:
            print("No GA4 accounts found for this user!")
            return

        print(f"Found {len(account_list)} account(s):")
        print()

        for i, account in enumerate(account_list):
            print(f"Account {i+1}:")
            print(f"  Name: {account.name}")
            print(f"  Display Name: {account.display_name}")
            print()

            # List properties for this account
            print(f"  [Step 2] Listing properties for account: {account.display_name}")

            try:
                properties = admin_client.list_properties(parent=account.name)
                property_list = list(properties)

                if not property_list:
                    print(f"  No properties found for this account")
                else:
                    print(f"  Found {len(property_list)} propert(ies):")
                    print()

                    for j, prop in enumerate(property_list):
                        # Extract property ID from name like "properties/123456789"
                        prop_id = prop.name.split('/')[-1]

                        print(f"  Property {j+1}:")
                        print(f"    Property ID: {prop_id}")
                        print(f"    Display Name: {prop.display_name}")
                        print(f"    Full Name: {prop.name}")
                        print()

            except Exception as e:
                print(f"  Error listing properties: {e}")

            print()

    except Exception as e:
        print(f"[ERROR] Failed to access GA4 Admin API: {e}")
        print()
        print("This might mean:")
        print("  1. The credentials don't have Admin API access")
        print("  2. The account has no GA4 properties")
        print("  3. Additional permissions are needed")

    print("=" * 80)
    print("COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    check_ga_properties()
