
import os
import requests
import time
import jwt
from dotenv import load_dotenv

load_dotenv()

MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "https://api.openanalyst.com/integrations")
OA_JWT_SECRET_KEY = os.getenv("OA_JWT_SECRET_KEY")
COMPOSIO_USER_ID = os.getenv("COMPOSIO_USER_ID", "default-user")
COMPOSIO_USER_EMAIL = os.getenv("COMPOSIO_USER_EMAIL", "user@example.com")

print(f"Target: {MCP_SERVER_URL}")
print(f"User: {COMPOSIO_USER_ID}")

# Test User IDs
user_ids = [
    COMPOSIO_USER_ID,               # 'anant-openanalyst'
    "anant.b@openanalyst.com",      # Email as ID?
    "658abcdef1234567890abcde"      # Spec example (valid hex)
]
url = f"{MCP_SERVER_URL}/api/integrations/googledocs/status" # The one that returned 401


for uid in user_ids:
    print(f"\n--- Testing User ID: {uid} with API Key Header ---")
    
    # Try x-api-key header with the Secret Key directly
    headers = {
        "x-api-key": OA_JWT_SECRET_KEY,
        "Content-Type": "application/json"
    }
    
    print(f"Request: GET {url}")
    try:
        response = requests.get(url, headers=headers, timeout=10)
        print(f"Response: {response.status_code}")
        print(f"Body: {response.text[:300]}")
    except Exception as e:
        print(f"Error: {e}")
