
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

def probe_provider_status():
    user_id = "6970d71ded6a259a9d28ec55" # Hardcoded for debugging
    toolkit = ComposeIOToolkit(user_id=user_id)
    
    providers_to_test = [
        "ga4", 
        "google_analytics", 
        "google_analytics_4", 
        "googleanalytics",
        "googleanalytics4"
    ]
    
    print(f"\n[PROBE] Checking connection status for user: {user_id}")
    
    # HARDCODED SECRET KEY (DEBUGGING ONLY)
    secret_key = "OA2026IntegrationMarketplaceSecretKey9X7mP3nQ5wR8tY2jK6hL4vB1zN"
    print(f"Using hardcoded secret key: {secret_key[:10]}...")

    if secret_key:
        try:
            token = generate_service_token(secret_key, user_id, 'user@example.com')
            print(f"Generated token with length: {len(token)}")
            
            # Re-initialize toolkit with token (this is KEY)
            # ComposeIOToolkit uses access_token if provided
            # But the class init logic is: access_token OR secret_key
            # If we pass user_id, it tries to use self.secret_key
            # Let's set the secret key manually on the instance or pass access_token
            
            # Using access_token directly is cleaner if we have it
            # But generate_service_token returns a JWT which acts like an access_token for the gateway?
            # No, generate_service_token creates a JWT signed with secret_key. 
            # ComposeIOToolkit when using access_token expects an OA access token.
            # ComposeIOToolkit when using secret_key generates the JWT internally.
            
            # So we should just set the secret key on the toolkit or env
            os.environ['OA_JWT_SECRET_KEY'] = secret_key
            toolkit = ComposeIOToolkit(user_id=user_id, secret_key=secret_key)
            
        except Exception as e:
            print(f"Token generation failed: {e}")
    else:
        print("WARNING: No secret key available!")

    for provider in providers_to_test:
        try:
            print(f"--- Checking: {provider} ---")
            status = toolkit.check_integration_status(provider)
            print(f"Result: {status}")
            
            # Also try listing actions if connected
            if 'active' in str(status):
                 print(f"Listing actions for {provider}:")
                 actions = toolkit.list_provider_actions(provider, use_cache=False)
                 print(actions[:200] + "...")
        except Exception as e:
            print(f"Error checking {provider}: {e}")

if __name__ == "__main__":
    probe_provider_status()
