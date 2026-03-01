
import os
from dotenv import load_dotenv

load_dotenv()

key = os.getenv("OA_JWT_SECRET_KEY")
user = os.getenv("COMPOSIO_USER_ID")
mcp_url = os.getenv("MCP_SERVER_URL")

print(f"KEY: {repr(key)}")
print(f"USER: {repr(user)}")
print(f"URL: {repr(mcp_url)}")
