
import os
import sys
from dotenv import load_dotenv

# Ensure project root is in path
sys.path.append(os.getcwd())

# Load environment variables
load_dotenv()

from tools.compose_io_toolkit import ComposeIOToolkit
from agno.utils.log import logger

# Configure logger
logger.setLevel("DEBUG")

print("--- Testing Google Docs Integration ---")
toolkit = ComposeIOToolkit()

# Monkey patch toolkit to print raw response
original_request = toolkit._request_with_retry

def debug_request(method, url, **kwargs):
    print(f"\nDEBUG REQUEST: {method} {url}")
    response = original_request(method, url, **kwargs)
    print(f"DEBUG RESPONSE: {response.status_code}")
    if response.status_code != 200:
        print(f"DEBUG BODY: {response.text}")
    return response

toolkit._request_with_retry = debug_request

print("\n1. Checking Status for 'googledocs'...")
try:
    status = toolkit.check_integration_status("googledocs")
    print(f"Status Result: {status}")
except Exception as e:
    print(f"Status FAILED: {e}")

print("\n2. Getting Connect Link for 'googledocs'...")
try:
    link = toolkit.get_connect_link("googledocs")
    print(f"Link Result: {link}")
except Exception as e:
    print(f"Link FAILED: {e}")

print("\n3. Getting Connect Link for 'gmail'...")
try:
    link = toolkit.get_connect_link("gmail")
    print(f"Link Result: {link}")
except Exception as e:
    print(f"Link FAILED: {e}")
    
print("\n4. Inspecting Headers/Auth (Redacted)...")
# Verify if secrets are loaded
print(f"OA_JWT_SECRET_KEY present: {bool(os.getenv('OA_JWT_SECRET_KEY'))}")
print(f"MCP_SERVER_URL: {os.getenv('MCP_SERVER_URL')}")
print("---------------------------------------")
