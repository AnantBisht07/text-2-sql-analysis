
import requests
import os
from dotenv import load_dotenv

load_dotenv()

BASE_DOMAIN = "https://api.openanalyst.com"
# Secret key from env
SECRET_KEY = os.getenv("OA_JWT_SECRET_KEY")

# Simple token generation (mock if needed, or import utils)
# For now we'll try without auth first or basic auth headers if we can import
try:
    from utils.auth import generate_service_token
    TOKEN = generate_service_token(SECRET_KEY, "test-user", "test@example.com")
except ImportError:
    print("Could not import auth utils, proceeding without token")
    TOKEN = "dummy"

HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json"
}

ENDPOINTS = [
    ("POST", "/api/integrations/connect"),
    ("POST", "/integrations/connect"),
    ("POST", "/connect"),
    ("GET", "/api/integrations"),
    ("GET", "/integrations"),
    ("GET", "/health"),
]

def probe():
    print(f"Probing {BASE_DOMAIN}...\n")
    
    for method, path in ENDPOINTS:
        url = f"{BASE_DOMAIN}{path}"
        try:
            if method == "GET":
                resp = requests.get(url, headers=HEADERS, timeout=10)
            else:
                resp = requests.post(url, headers=HEADERS, json={"provider": "gmail"}, timeout=10)
            
            print(f"[{method}] {url}")
            print(f"Status: {resp.status_code}")
            try:
                print(f"Body: {resp.json()}")
            except:
                print(f"Body: {resp.text[:200]}")
            print("-" * 30)
            
        except Exception as e:
            print(f"Error probing {url}: {e}")
            print("-" * 30)

if __name__ == "__main__":
    probe()
