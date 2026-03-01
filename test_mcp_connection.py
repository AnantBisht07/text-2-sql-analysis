#!/usr/bin/env python3
"""
Test MCP Gateway Connectivity
Tests different base URL configurations to find the correct one
"""
import os
import requests
from utils.auth import generate_service_token

# Test configurations
TEST_CONFIGS = [
    {
        "name": "Current Config (with /integrations)",
        "base_url": "https://api.openanalyst.com/integrations",
        "test_endpoint": "/api/integrations/gmail/status"
    },
    {
        "name": "Without /integrations",
        "base_url": "https://api.openanalyst.com",
        "test_endpoint": "/api/integrations/gmail/status"
    },
    {
        "name": "Direct integration endpoint",
        "base_url": "https://api.openanalyst.com/integrations",
        "test_endpoint": "/gmail/status"
    }
]

def test_connection(config):
    """Test MCP connection with given configuration"""
    print(f"\n{'='*80}")
    print(f"Testing: {config['name']}")
    print(f"{'='*80}")

    base_url = config['base_url']
    endpoint = config['test_endpoint']
    full_url = f"{base_url}{endpoint}"

    print(f"Base URL: {base_url}")
    print(f"Endpoint: {endpoint}")
    print(f"Full URL: {full_url}")

    # Generate JWT token
    secret_key = os.getenv("OA_JWT_SECRET_KEY")
    user_id = os.getenv("COMPOSIO_USER_ID", "anant-openanalyst")
    email = os.getenv("COMPOSIO_USER_EMAIL", "anant.b@openanalyst.com")

    if not secret_key:
        print("[FAIL] ERROR: OA_JWT_SECRET_KEY not found in environment")
        return False

    try:
        token = generate_service_token(secret_key, user_id, email)
        print(f"[OK] JWT Token generated: {token[:50]}...")

        # Make request
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

        print(f"\nMaking request...")
        response = requests.get(full_url, headers=headers, timeout=10)

        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")

        if response.status_code == 200:
            print(f"[OK] SUCCESS!")
            print(f"Response: {response.text[:500]}")
            return True
        elif response.status_code == 401:
            print(f"[FAIL] Authentication failed (401)")
            print(f"Response: {response.text[:500]}")
            return False
        elif response.status_code == 404:
            print(f"[FAIL] Endpoint not found (404)")
            print(f"Response: {response.text[:200]}")
            return False
        else:
            print(f"[WARN]  Unexpected status: {response.status_code}")
            print(f"Response: {response.text[:500]}")
            return False

    except requests.exceptions.Timeout:
        print(f"[FAIL] Connection timeout (>10s)")
        return False
    except requests.exceptions.ConnectionError as e:
        print(f"[FAIL] Connection error: {e}")
        return False
    except Exception as e:
        print(f"[FAIL] Error: {e}")
        return False

def main():
    """Run all connection tests"""
    print("="*80)
    print("MCP GATEWAY CONNECTION TEST")
    print("="*80)

    # Load environment
    from dotenv import load_dotenv
    load_dotenv()

    print(f"\nEnvironment Variables:")
    print(f"  MCP_SERVER_URL: {os.getenv('MCP_SERVER_URL')}")
    print(f"  COMPOSIO_USER_ID: {os.getenv('COMPOSIO_USER_ID')}")
    print(f"  COMPOSIO_USER_EMAIL: {os.getenv('COMPOSIO_USER_EMAIL')}")
    print(f"  OA_JWT_SECRET_KEY: {'[SET]' if os.getenv('OA_JWT_SECRET_KEY') else '[NOT SET]'}")

    # Run tests
    results = []
    for config in TEST_CONFIGS:
        success = test_connection(config)
        results.append((config['name'], success))

    # Summary
    print(f"\n{'='*80}")
    print("TEST SUMMARY")
    print(f"{'='*80}")
    for name, success in results:
        status = "[OK] PASS" if success else "[FAIL] FAIL"
        print(f"{status} - {name}")

    print(f"\n{'='*80}")
    successful = [name for name, success in results if success]
    if successful:
        print(f"[OK] Working configuration(s): {', '.join(successful)}")
        print(f"\nRecommendation: Update MCP_SERVER_URL in .env to use the working configuration")
    else:
        print(f"[FAIL] No working configuration found")
        print(f"\nPossible issues:")
        print(f"  1. MCP Gateway URL is incorrect")
        print(f"  2. JWT secret key doesn't match gateway")
        print(f"  3. Gateway is not running or unreachable")
        print(f"  4. User ID/email not authorized")

if __name__ == "__main__":
    main()
