
import os
import sys
import requests
import time

# Add project root to path
sys.path.append(os.getcwd())

from dotenv import load_dotenv
from utils.auth import generate_service_token

load_dotenv()

BASE_URL = os.getenv("MCP_SERVER_URL", "https://api.openanalyst.com")
SECRET_KEY = os.getenv("OA_JWT_SECRET_KEY")
USER_ID = os.getenv("COMPOSIO_USER_ID", "default-user")
EMAIL = os.getenv("COMPOSIO_USER_EMAIL", "user@example.com")

if not SECRET_KEY:
    print("Error: OA_JWT_SECRET_KEY not found in env")
    sys.exit(1)

def get_headers():
    token = generate_service_token(SECRET_KEY, USER_ID, EMAIL)
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

def probe_url(base, path):
    url = f"{base}{path}"
    print(f"Probing {url}...")
    try:
        response = requests.get(url, headers=get_headers(), timeout=5)
        print(f"Status: {response.status_code}")
        # print(f"Response: {response.text[:100]}")
        if response.status_code != 404:
             print("!!! FOUND POTENTIAL MATCH !!!")
    except Exception as e:
        print(f"Error: {e}")
    print("-" * 30)

def probe_post(url):
    print(f"Probing POST {url}...")
    try:
        # Need payload for connect
        payload = {"provider": "gmail", "redirect_url": "https://example.com"}
        response = requests.post(url, headers=get_headers(), json=payload, timeout=10)
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:300]}")
    except Exception as e:
        print(f"Error: {e}")
    print("-" * 30)

def main():
    # User suggested base: https://api.openanalyst.com/integrations
    # Doc says endpoint: /api/integrations/connect OR maybe just /connect relative to base?
    
    # 1. Base + /connect -> https://api.openanalyst.com/integrations/connect
    probe_post("https://api.openanalyst.com/integrations/connect")
    
    # 2. Base + /api/integrations/connect -> https://api.openanalyst.com/integrations/api/integrations/connect
    probe_post("https://api.openanalyst.com/integrations/api/integrations/connect")

    # 3. Just https://api.openanalyst.com/api/integrations/connect (Previous failure, checking again with POST)
    probe_post("https://api.openanalyst.com/api/integrations/connect")

if __name__ == "__main__":
    main()
