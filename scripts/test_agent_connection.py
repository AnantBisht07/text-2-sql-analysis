import os
import sys
from dotenv import load_dotenv

# Ensure project root is in path
sys.path.append(os.getcwd())

# Load environment variables
load_dotenv()

from agents.mcp_data_agent import mcp_data_agent
from agno.utils.log import logger

# Configure logger to show info
logger.setLevel("INFO")

print("--- Testing Agent Connection Capability ---")
print("User: Connect my Gmail")
print("Agent is thinking...")

# Ask the agent to connect gmail
# The agent should call check_integration_status -> get_connect_link
response = mcp_data_agent.run("Connect my Gmail")

print("\n--- Agent Response ---")
print(response.content)
print("-----------------------")
