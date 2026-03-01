
import os
import sys
import asyncio
from dotenv import load_dotenv

# Add project root to path
sys.path.insert(0, os.getcwd())

from tools.compose_io_toolkit import ComposeIOToolkit
from utils.auth import generate_service_token

# Load env
load_dotenv('.env')

def check_actions():
    user_id = "6970d71ded6a259a9d28ec55" # From user request
    toolkit = ComposeIOToolkit(user_id=user_id)
    
    print(f"\n[INFO] Checking actions for provider: google_analytics_4 (User: {user_id})")
    try:
        actions = toolkit.list_provider_actions("google_analytics_4", use_cache=False)
        print(actions)
    except Exception as e:
        print(f"Error checking google_analytics_4: {e}")

    print("\n[INFO] Checking actions for provider: ga4")
    try:
        actions_ga4 = toolkit.list_provider_actions("ga4", use_cache=False)
        print(actions_ga4)
    except Exception as e:
        print(f"Error checking ga4: {e}")

if __name__ == "__main__":
    check_actions()
