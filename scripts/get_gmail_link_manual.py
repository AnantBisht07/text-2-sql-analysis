
import os
import sys

# Add project root to path
sys.path.append(os.getcwd())

from tools.compose_io_toolkit import ComposeIOToolkit
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def main():
    print("Initializing ComposeIOToolkit (Real Mode)...")
    
    # Force real toolkit by not using the logic in sql_agent that checks USE_MOCK_MCP
    # ComposeIOToolkit itself relies on MCP_SERVER_URL and OA_JWT_SECRET_KEY which should be in .env
    
    try:
        toolkit = ComposeIOToolkit()
        print("Toolkit initialized.")
        
        print("Fetching Gmail connection link...")
        link_message = toolkit.get_connect_link("gmail")
        
        print("\n" + "="*50)
        print(link_message)
        print("="*50 + "\n")
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
