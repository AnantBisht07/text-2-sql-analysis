"""
Quick test script for Gmail fetching via ComposeIO

Usage:
    python test_gmail_fetch.py <access_token>

Example:
    python test_gmail_fetch.py "eyJ..."
"""

import sys
import json
import os
from pathlib import Path
from dotenv import load_dotenv
from tools.compose_io_toolkit import ComposeIOToolkit

# Load .env file
project_root = Path(__file__).parent
env_path = project_root / '.env'
load_dotenv(env_path)
print(f"Loaded .env from: {env_path}")
print(f"MCP_SERVER_URL: {os.getenv('MCP_SERVER_URL', 'NOT SET')}")

def test_gmail_fetch(access_token: str):
    """Test Gmail fetch with real access token"""

    print("\n" + "="*80)
    print("TESTING GMAIL FETCH VIA COMPOSEIO")
    print("="*80)

    # Create toolkit with access token
    print(f"\n[Step 1] Creating ComposeIO toolkit...")
    toolkit = ComposeIOToolkit(access_token=access_token)
    print(f"  ✅ Toolkit created")

    # Test 1: Check Gmail integration status
    print(f"\n[Step 2] Checking Gmail integration status...")
    status_result = toolkit.check_integration_status("gmail")
    print(f"  Status response: {status_result}")

    # Test 2: Fetch Gmail emails
    print(f"\n[Step 3] Fetching Gmail emails...")
    params = {
        "q": "after:2025/11/11",  # Last 3 months
        "max_results": 10  # Just 10 for testing
    }

    print(f"  Query: {params['q']}")
    print(f"  Max results: {params['max_results']}")

    result_str = toolkit.execute_action(
        action="GMAIL_FETCH_EMAILS",
        params=json.dumps(params)
    )

    print(f"\n[Step 4] Response received:")
    print(f"  Type: {type(result_str)}")
    print(f"  Length: {len(result_str)} chars")
    print(f"  First 500 chars: {str(result_str)[:500]}")

    # Try to parse as JSON
    print(f"\n[Step 5] Attempting JSON parse...")
    try:
        data = json.loads(result_str)
        print(f"  ✅ JSON parse successful!")
        print(f"  Keys: {list(data.keys()) if isinstance(data, dict) else 'N/A (not a dict)'}")

        if isinstance(data, dict):
            # Check for nested structure
            if 'data' in data and isinstance(data['data'], dict):
                nested = data['data']
                if 'messages' in nested:
                    print(f"  Messages count: {len(nested['messages'])}")
                    if len(nested['messages']) > 0:
                        print(f"  First message keys: {list(nested['messages'][0].keys())[:10]}")
            elif 'messages' in data:
                print(f"  Messages count: {len(data['messages'])}")
                if len(data['messages']) > 0:
                    print(f"  First message keys: {list(data['messages'][0].keys())[:10]}")

    except json.JSONDecodeError as e:
        print(f"  ❌ JSON parse failed: {e}")
        print(f"  This means ComposeIO returned an error message, not JSON")
        print(f"  Full response: {result_str}")

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_gmail_fetch.py <access_token>")
        print("\nExample:")
        print('  python test_gmail_fetch.py "eyJ..."')
        sys.exit(1)

    access_token = sys.argv[1]
    test_gmail_fetch(access_token)
