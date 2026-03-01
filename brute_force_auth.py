
import os
import requests
import time
import jwt
import base64
from dotenv import load_dotenv

load_dotenv()

MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "https://api.openanalyst.com/integrations")
SECRET_KEY = os.getenv("OA_JWT_SECRET_KEY")
USER_ID = os.getenv("COMPOSIO_USER_ID")
EMAIL = os.getenv("COMPOSIO_USER_EMAIL")

print(f"Target Base: {MCP_SERVER_URL}")
print(f"Secret Key: {SECRET_KEY[:10]}...")

# 1. Define Test Candidates
user_ids = [USER_ID, "658abcdef1234567890abcde", EMAIL]
endpoints = [
    f"{MCP_SERVER_URL}/api/integrations/googledocs/status",
    f"{MCP_SERVER_URL}/api/integrations" # List integrations (might differ)
]

# 2. Define Signing Key Variants
key_variants = {
    "raw": SECRET_KEY,
    # "b64_decoded": base64.urlsafe_b64decode(SECRET_KEY + "===") # logic to try decoding if it looks encoded
}

# 3. Define Header Schemes
def make_headers(token=None, api_key=None):
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    if api_key:
        h["x-api-key"] = api_key
        h["X-Secret-Key"] = api_key
        h["api-key"] = api_key
    return h

print("\n=== STARTING EXHAUSTIVE AUTH TEST ===")

for ep in endpoints:
    print(f"\n[Endpoint] {ep}")
    
    # A. Test API Key Direct
    print("  [Test] API Key Headers")
    try:
        resp = requests.get(ep, headers=make_headers(api_key=SECRET_KEY), timeout=5)
        print(f"    -> Code: {resp.status_code}")
        if resp.status_code != 401:
            print(f"    *** SUCCESS/DIFFERENT *** Body: {resp.text[:200]}")
    except Exception as e:
        print(f"    Err: {e}")

    # B. Test JWT Variants
    for uid in user_ids:
        for kname, kval in key_variants.items():
            print(f"  [Test] JWT (User={uid}, Key={kname})")
            
            payload = {
                "user_id": uid,
                "email": EMAIL,
                "iat": int(time.time()),
                "exp": int(time.time()) + 60,
                "iss": "openanalyst-desktop"
            }
            try:
                token = jwt.encode(payload, kval, algorithm="HS256")
                resp = requests.get(ep, headers=make_headers(token=token), timeout=5)
                print(f"    -> Code: {resp.status_code}")
                if resp.status_code not in [401, 403]:
                     print(f"    *** MATCH *** Body: {resp.text[:200]}")
            except Exception as e:
                print(f"    Err: {e}")

            # Query Param Test
            try:
                q_url = f"{ep}?token={token}"
                resp = requests.get(q_url, headers={"Content-Type": "application/json"}, timeout=5)
                if resp.status_code not in [401, 403]:
                    print(f"    *** QUERY PARAM MATCH *** Code: {resp.status_code}")
            except:
                pass

print("\n=== DONE ===")
