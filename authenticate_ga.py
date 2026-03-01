#!/usr/bin/env python3
"""
Authenticate Google Analytics Direct API

This script will open a browser window for you to authenticate with Google.
Make sure to log in with the Google account that has access to property 21729668 (10x.in).
"""
import sys
import os
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

from tools.ga_toolkit import GoogleAnalyticsToolkit

def main():
    """Run Google Analytics OAuth authentication flow"""

    print("=" * 80)
    print("GOOGLE ANALYTICS AUTHENTICATION")
    print("=" * 80)
    print()
    print("This will open a browser window for you to authenticate with Google.")
    print()
    print("IMPORTANT: Log in with the Google account that has access to:")
    print("  - Property ID: 21729668")
    print("  - Website: 10x.in")
    print()
    print("If you're already connected via ComposeIO with deepak.c@openanalyst.com,")
    print("make sure to use the SAME account here.")
    print()

    input("Press ENTER to continue...")
    print()

    # Create toolkit with property ID
    ga_toolkit = GoogleAnalyticsToolkit(property_id="21729668")

    print("[Step 1] Starting OAuth authentication flow...")
    print("-" * 80)

    # Start OAuth flow
    result = ga_toolkit.connect_google_analytics()

    print()
    print("[Result]")
    print(result)
    print()

    # Test connection
    print("[Step 2] Testing connection...")
    print("-" * 80)

    status = ga_toolkit.check_ga_connection()
    print(status)
    print()

    # Try a simple test report
    print("[Step 3] Testing report fetch (last 7 days)...")
    print("-" * 80)

    test_result = ga_toolkit.run_ga_report(
        metrics="activeUsers,sessions",
        dimensions="date",
        start_date="7daysAgo",
        end_date="today"
    )

    print(test_result[:500])  # Print first 500 chars
    print()

    if "status" in test_result and "success" in test_result:
        print("=" * 80)
        print("[SUCCESS] Google Analytics authenticated and working!")
        print("=" * 80)
        print()
        print("Credentials saved to: ga_token.json")
        print("You can now use the GA integration in your app.")
    else:
        print("=" * 80)
        print("[ERROR] Authentication or test failed")
        print("=" * 80)
        print()
        print("Please check:")
        print("  1. You logged in with the correct Google account")
        print("  2. The account has access to property 21729668")
        print("  3. You granted all required permissions")

if __name__ == "__main__":
    main()
