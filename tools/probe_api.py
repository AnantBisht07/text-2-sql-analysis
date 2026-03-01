import requests
import os
import sys

# Load env manually since we are running as a script
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

JWT_SECRET = os.getenv("OA_JWT_SECRET_KEY")
MCP_URL = os.getenv("MCP_SERVER_URL", "https://api.openanalyst.com")

if not JWT_SECRET:
    print("Error: OA_JWT_SECRET_KEY not found in env")
    sys.exit(1)

# Generate Token
import jwt
import time
payload = {
    "user_id": "test-probe-1",
    "email": "test@probe.com",
    "exp": int(time.time()) + 60,
    "iss": "openanalyst-desktop"
}
token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")

headers = {"Authorization": f"Bearer {token}"}

print(f"Server URL: {MCP_URL}")

# Test both GET and POST methods as user suggested
endpoints_get = [
    "/api/integrations/connected",  # List connected integrations
    "/api/integrations/gmail/status",  # Specific provider status
    "/api/tools/gmail/actions",  # List actions
]

endpoints_post = [
    ("/api/integrations/connect", {"provider": "gmail", "redirect_url": "https://test.com"}),
]

print("\n--- Probing GET Endpoints ---")
for endpoint in endpoints_get:
    url = f"{MCP_URL}{endpoint}"
    try:
        resp = requests.get(url, headers=headers, timeout=5)
        print(f"GET {url} -> Status: {resp.status_code}")
        print(f"Response: {resp.text[:300]}...")
    except Exception as e:
        print(f"GET {url} -> Error: {e}")

print("\n--- Probing POST Endpoints (with JSON body) ---")
for endpoint, body in endpoints_post:
    url = f"{MCP_URL}{endpoint}"
    try:
        resp = requests.post(url, json=body, headers=headers, timeout=5)
        print(f"POST {url} -> Status: {resp.status_code}")
        print(f"Body sent: {body}")
        print(f"Response: {resp.text[:300]}...")
    except Exception as e:
        print(f"POST {url} -> Error: {e}")
