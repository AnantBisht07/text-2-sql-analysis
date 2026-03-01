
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

print("--- Testing Toolkit Methods ---")
toolkit = ComposeIOToolkit()

print("\n1. Checking Status for 'gmail'...")
status = toolkit.check_integration_status("gmail")
print(f"Status Result: {status}")

print("\n2. Getting Connect Link for 'gmail'...")
link = toolkit.get_connect_link("gmail")
print(f"Link Result: {link}")
print("-------------------------------")
