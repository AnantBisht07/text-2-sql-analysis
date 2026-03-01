#!/usr/bin/env python3
"""
Test Programmatic OAuth Flow for Gmail Connection

Demonstrates how to get OAuth URL programmatically without UI
"""
import os
import json
import requests
from dotenv import load_dotenv

load_dotenv()

# Your token
TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc2OTUxNjA4MSwiZXhwIjoxNzY5NjAyNDgxLCJqdGkiOiI4MTcyMDJhYi01NWQ0LTQ4MmQtOGE5Ny0zZjBmZTQ2YmUzZDEifQ.y7MsSSs1hY6f_WjrRHNXX0sc-B__XLyVwHW5vW2FPzQ"

MCP_BASE_URL = "https://api.openanalyst.com/integrations"

def get_oauth_url_for_gmail():
    """
    Get OAuth connection URL for Gmail programmatically
    This URL can be shown to user in OpenAnalyst UI
    """
    print("="*80)
    print("STEP 1: Get OAuth URL for Gmail Connection")
    print("="*80)

    url = f"{MCP_BASE_URL}/api/integrations/connect"
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "provider": "gmail",
        "redirect_url": "https://web.openanalyst.com/oauth/callback"
    }

    print(f"\nCalling: POST {url}")
    print(f"Payload: {json.dumps(payload, indent=2)}")

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        print(f"\nStatus Code: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            print(f"\nSuccess! Response:")
            print(json.dumps(data, indent=2))

            auth_url = data.get("auth_url")
            if auth_url:
                print(f"\n{'='*80}")
                print("✅ OAuth URL Retrieved Successfully!")
                print(f"{'='*80}")
                print(f"\nOAuth URL: {auth_url}")
                print(f"\nWhat OpenAnalyst frontend should do:")
                print(f"  1. Show button: 'Connect Gmail'")
                print(f"  2. On click: Open popup/iframe with this URL")
                print(f"  3. User authorizes → Popup closes")
                print(f"  4. Gmail is now connected!")
                print(f"  5. User can retry their email query")
                return auth_url
        else:
            print(f"\nError Response:")
            print(response.text)
            return None

    except Exception as e:
        print(f"\nError: {e}")
        return None


def check_gmail_status():
    """Check if Gmail is already connected"""
    print("\n" + "="*80)
    print("STEP 2: Check Gmail Connection Status")
    print("="*80)

    url = f"{MCP_BASE_URL}/api/integrations/gmail/status"
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json"
    }

    print(f"\nCalling: GET {url}")

    try:
        response = requests.get(url, headers=headers, timeout=10)
        print(f"\nStatus Code: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            print(f"\nResponse:")
            print(json.dumps(data, indent=2))

            status = data.get("status")
            if status == "active":
                print(f"\n✅ Gmail is CONNECTED!")
                print(f"   Connected email: {data.get('connected_email')}")
                return True
            else:
                print(f"\n❌ Gmail is NOT connected")
                print(f"   Status: {status}")
                return False
        else:
            print(f"\nError: {response.text}")
            return False

    except Exception as e:
        print(f"\nError: {e}")
        return False


def simulate_chat_request_with_oauth_response():
    """
    Simulate what the chat endpoint SHOULD return when Gmail not connected
    """
    print("\n" + "="*80)
    print("STEP 3: Simulated Enhanced Chat Response")
    print("="*80)

    # Check if Gmail is connected
    is_connected = check_gmail_status()

    if not is_connected:
        # Get OAuth URL
        auth_url = get_oauth_url_for_gmail()

        if auth_url:
            # This is what chat endpoint SHOULD return
            enhanced_response = {
                "project_id": "test-deepak-project",
                "user_id": "6970d71ded6a259a9d28ec55",
                "message": "Show me my latest 5 emails",
                "response": "To access your Gmail emails, please connect your Gmail account first. Click the button below to authorize access.",
                "timestamp": "2026-01-28T08:30:00Z",
                "action_required": {
                    "type": "oauth_connect",
                    "provider": "gmail",
                    "provider_name": "Gmail",
                    "auth_url": auth_url,
                    "instructions": "Click 'Connect Gmail' to authorize access to your emails"
                }
            }

            print("\n" + "="*80)
            print("✅ ENHANCED CHAT RESPONSE (What OpenAnalyst Should Receive)")
            print("="*80)
            print(json.dumps(enhanced_response, indent=2))

            print("\n" + "="*80)
            print("Frontend Implementation Guide:")
            print("="*80)
            print("""
When chat response contains 'action_required' field:

1. Check if action_required.type == "oauth_connect"
2. Show a prominent button: "Connect Gmail"
3. Button action:
   ```javascript
   window.open(
     action_required.auth_url,
     'oauth_popup',
     'width=600,height=700'
   );
   ```
4. Listen for popup close (OAuth callback handles redirect)
5. Show message: "Gmail connected! Please retry your query"
6. User clicks send again → Now emails will load!
            """)

            return enhanced_response
    else:
        print("\n✅ Gmail already connected! User can query emails directly.")
        return None


def main():
    print("="*80)
    print("PROGRAMMATIC OAUTH FLOW TEST")
    print("Demonstrating API-only Gmail connection")
    print("="*80)

    print(f"\nUser: deepak.c@openanalyst.com")
    print(f"Token: {TOKEN[:50]}...")

    # Simulate the flow
    simulate_chat_request_with_oauth_response()

    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print("""
✅ YES - You can connect Gmail via API only (no UI redirect needed)

How it works:
1. User asks: "Show me my emails"
2. Chat API detects: Gmail not connected
3. Chat API calls: POST /api/integrations/connect
4. Gets OAuth URL from MCP Gateway
5. Returns enhanced response with OAuth URL
6. OpenAnalyst frontend shows: "Connect Gmail" button
7. Button opens OAuth popup (still on openanalyst.com domain)
8. User authorizes → Popup closes
9. User retries query → ✅ Emails load!

Key Point: OAuth REQUIRES user interaction (authorization), but it happens
within OpenAnalyst's UI via popup - no redirect to external UI needed!
    """)


if __name__ == "__main__":
    main()
