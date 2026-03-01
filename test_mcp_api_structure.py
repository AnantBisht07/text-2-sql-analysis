#!/usr/bin/env python3
"""
Test MCP API Structure Based on SERVER_TO_SERVER_API.md

According to the doc:
- Base URL: https://api.openanalyst.com/integrations
- Endpoint: /api/integrations/{provider}/status

This script tests different interpretations to find the correct one.
"""
import os
import requests
from dotenv import load_dotenv
from utils.auth import generate_service_token

load_dotenv()

def test_url(description, full_url, use_jwt=True):
    """Test a URL and print results"""
    print(f"\n{'='*80}")
    print(f"Test: {description}")
    print(f"{'='*80}")
    print(f"URL: {full_url}")

    # Get token
    if use_jwt:
        secret_key = os.getenv("OA_JWT_SECRET_KEY")
        user_id = os.getenv("COMPOSIO_USER_ID", "anant-openanalyst")
        email = os.getenv("COMPOSIO_USER_EMAIL", "anant.b@openanalyst.com")
        token = generate_service_token(secret_key, user_id, email)
    else:
        # For testing: would use actual user access token
        token = "dummy_access_token"

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    try:
        response = requests.get(full_url, headers=headers, timeout=10)
        print(f"Status: {response.status_code}")

        if response.status_code == 200:
            print("[SUCCESS] This endpoint works!")
            print(f"Response: {response.json()}")
            return True
        elif response.status_code == 401:
            print("[AUTH FAIL] Authentication failed - but endpoint exists!")
            print(f"Response: {response.text[:200]}")
            return "auth_fail"
        elif response.status_code == 404:
            print("[NOT FOUND] Endpoint doesn't exist")
            print(f"Response: {response.text[:200]}")
            return False
        else:
            print(f"[OTHER] Status: {response.status_code}")
            print(f"Response: {response.text[:200]}")
            return False
    except Exception as e:
        print(f"[ERROR] {e}")
        return False

def main():
    print("="*80)
    print("MCP API STRUCTURE TEST")
    print("Based on SERVER_TO_SERVER_API.md")
    print("="*80)

    # Test different URL combinations for "Get Integration Status" endpoint
    # According to doc: Base URL = https://api.openanalyst.com/integrations
    #                   Endpoint = /api/integrations/{provider}/status

    tests = [
        {
            "desc": "Doc literal: Base + full endpoint path",
            "url": "https://api.openanalyst.com/integrations/api/integrations/gmail/status",
            "note": "Base URL + /api/integrations/gmail/status"
        },
        {
            "desc": "Domain only base: https://api.openanalyst.com",
            "url": "https://api.openanalyst.com/api/integrations/gmail/status",
            "note": "Treating base as domain only"
        },
        {
            "desc": "Endpoint without /api prefix",
            "url": "https://api.openanalyst.com/integrations/gmail/status",
            "note": "Base + /gmail/status (no /api)"
        },
        {
            "desc": "Full path with /integrations base",
            "url": "https://api.openanalyst.com/integrations/integrations/gmail/status",
            "note": "Maybe docs meant /integrations as subdirectory?"
        }
    ]

    results = []
    for test in tests:
        result = test_url(test["desc"], test["url"])
        results.append({
            "desc": test["desc"],
            "url": test["url"],
            "note": test["note"],
            "result": result
        })

    # Summary
    print(f"\n{'='*80}")
    print("RESULTS SUMMARY")
    print(f"{'='*80}")

    for r in results:
        if r["result"] is True:
            status = "[OK] WORKS"
        elif r["result"] == "auth_fail":
            status = "[AUTH] Endpoint exists, auth issue"
        else:
            status = "[FAIL] Not found"

        print(f"\n{status}")
        print(f"  Description: {r['desc']}")
        print(f"  URL: {r['url']}")
        print(f"  Note: {r['note']}")

    # Recommendation
    print(f"\n{'='*80}")
    print("RECOMMENDATION")
    print(f"{'='*80}")

    working = [r for r in results if r["result"] in [True, "auth_fail"]]
    if working:
        best = working[0]
        print(f"[OK] Use this URL structure:")
        print(f"     {best['url']}")
        print(f"\n[OK] For ComposeIO Toolkit:")
        if "/api/integrations" in best['url']:
            print(f"     MCP_SERVER_URL=https://api.openanalyst.com")
            print(f"     (toolkit will append /api/integrations/...)")
        else:
            print(f"     MCP_SERVER_URL=https://api.openanalyst.com/integrations")
            print(f"     (toolkit should append /{{provider}}/status without /api)")
    else:
        print("[FAIL] No working URL structure found!")
        print("\nPossible issues:")
        print("  1. Server is not running at api.openanalyst.com")
        print("  2. Documentation is incorrect")
        print("  3. JWT authentication is failing")

if __name__ == "__main__":
    main()
