# MCP Connection Error - Diagnosis & Fix

**Date:** January 22, 2026
**Error:** "routing issue" when checking Gmail connection

---

## 🔴 Root Cause

### The Problem:
Your `.env` file points to `https://api.openanalyst.com` as the MCP server, but this server:
1. **Does NOT have MCP integration endpoints** (`/api/integrations/*`)
2. **Is a different type of server** (AI API Gateway, not MCP Gateway)
3. **Missing required endpoints** for Gmail/Slack connections

### Test Results:
```
MCP_SERVER_URL=https://api.openanalyst.com
User ID: None (not passed to Docker)
Email: None (not passed to Docker)

Test: POST /api/integrations/connect
Result: 404 Not Found
Error: "Route POST /integrations/connect not found"
```

### Available Endpoints (What the server HAS):
```
✅ GET /health
✅ POST/GET/DELETE /keys (JWT auth)
✅ POST /credits/* (credits management)
✅ POST /ai/chat, GET /ai/models (OpenAI format)
✅ POST /v1/messages (Anthropic format)
✅ GET /analytics/*
```

### Missing Endpoints (What you NEED):
```
❌ POST /api/integrations/connect
❌ GET /api/integrations/{provider}/status
❌ POST /api/integrations/disconnect
❌ GET /api/tools/{provider}/actions
❌ POST /api/tools/execute
```

---

## ✅ Solutions

### **Option 1: Use Correct Production MCP Server** (If Available)

If there's a separate MCP Gateway server, update [.env](.env):

```bash
# Change from:
MCP_SERVER_URL=https://api.openanalyst.com

# To (example - ask your team for the correct URL):
MCP_SERVER_URL=https://mcp.openanalyst.com
# OR
MCP_SERVER_URL=https://compose-u.openanalyst.com
# OR
MCP_SERVER_URL=https://gateway.openanalyst.com
```

**Action:** Contact the OpenAnalyst team and ask:
- "What is the URL for the MCP Gateway server that handles Gmail/Slack integrations?"
- "Is there a separate Compose-U server endpoint?"

---

### **Option 2: Run Local MCP Server** (Recommended for Development)

Run your own local MCP Gateway server.

#### **Step 1: Check if MCP Server Docker Image Exists**

```bash
# Search Docker Hub
docker search openanalyst/compose-u
# OR
docker search openanalyst/mcp-gateway
```

#### **Step 2: Add to compose.yaml**

If image exists, add this service:

```yaml
services:
  compose-u:
    image: openanalyst/compose-u:latest  # Or whatever the image name is
    restart: unless-stopped
    ports:
      - "8080:8080"
    environment:
      OA_JWT_SECRET_KEY: ${OA_JWT_SECRET_KEY}
      # Add Gmail OAuth credentials here
      GMAIL_CLIENT_ID: ${GMAIL_CLIENT_ID}
      GMAIL_CLIENT_SECRET: ${GMAIL_CLIENT_SECRET}
    networks:
      - agent-os
```

#### **Step 3: Update .env**

```bash
# Local MCP server
MCP_SERVER_URL=http://compose-u:8080
```

#### **Step 4: Restart**

```bash
docker compose up -d --build
```

---

### **Option 3: Use Mock MCP for Testing** (Quick Fix)

For now, you can test the Virtual DB layer without real Gmail by using mocked responses.

#### **Create Mock MCP Toolkit:**

Create `tools/mock_compose_toolkit.py`:

```python
"""Mock ComposeIO Toolkit for testing without real MCP server"""
import json
from typing import Dict, Any
from agno.tools import Toolkit

class MockComposeIOToolkit(Toolkit):
    def __init__(self):
        super().__init__(name="mock_compose_io_toolkit")
        self.register(self.check_integration_status)
        self.register(self.get_connect_link)
        self.register(self.execute_action)

    def check_integration_status(self, provider: str) -> str:
        """Mock: Always return connected"""
        return json.dumps({"status": "active", "message": "Mock connection active"})

    def get_connect_link(self, provider: str) -> str:
        """Mock: Return fake link"""
        return f"Mock: {provider} is already connected (using mock data)"

    def execute_action(self, action: str, params: str = "{}") -> str:
        """Mock: Return sample Gmail data"""
        if "GMAIL" in action:
            mock_emails = [
                {
                    "id": "mock-001",
                    "sender": "alice@example.com",
                    "recipient": "you@example.com",
                    "subject": "Test Email 1",
                    "date": "2024-01-20",
                    "is_unread": True,
                    "is_sent": False,
                    "snippet": "This is a mock email for testing"
                },
                {
                    "id": "mock-002",
                    "sender": "bob@example.com",
                    "recipient": "you@example.com",
                    "subject": "Test Email 2",
                    "date": "2024-01-21",
                    "is_unread": False,
                    "is_sent": False,
                    "snippet": "Another mock email"
                }
            ]
            return json.dumps({"success": True, "result": mock_emails})
        return json.dumps({"success": False, "error": "Mock: Action not supported"})
```

#### **Use Mock in Virtual DB:**

```python
from tools.mock_compose_toolkit import MockComposeIOToolkit

# In your test code:
executor = VirtualQueryExecutor(
    compose_toolkit=MockComposeIOToolkit(),
    enable_cache=True
)
```

---

### **Option 4: Build Your Own MCP Gateway** (Advanced)

If no MCP server exists, you can build one using the spec:

1. **Technology Stack:**
   - FastAPI (Python web framework)
   - OAuth2 for Gmail/Slack authentication
   - JWT for internal auth

2. **Required Endpoints:**
   ```
   POST /api/integrations/connect
   GET /api/integrations/{provider}/status
   POST /api/integrations/disconnect
   GET /api/tools/{provider}/actions
   POST /api/tools/execute
   ```

3. **Reference Implementation:**
   - Check if OpenAnalyst has a public MCP gateway repo on GitHub
   - OR use Composio.dev's open-source gateway as reference

---

## 🔧 Immediate Fix Steps

### **Step 1: Fix Environment Variables** ✅ DONE

I already updated [compose.yaml](compose.yaml) to pass user credentials:

```yaml
COMPOSIO_USER_ID: ${COMPOSIO_USER_ID}
COMPOSIO_USER_EMAIL: ${COMPOSIO_USER_EMAIL}
```

### **Step 2: Restart Docker**

```bash
cd c:\Users\p\Downloads\text-2-sql_openanalyst-main\text-2-sql_openanalyst-main
docker compose restart agent-os
```

### **Step 3: Choose Your Solution**

Pick one of the options above:
- ✅ **Option 1**: Get correct MCP server URL from your team
- ✅ **Option 2**: Run local MCP server
- ✅ **Option 3**: Use mock for testing (quickest)
- ✅ **Option 4**: Build your own (most work)

---

## 📊 What Works vs What Doesn't

### ✅ **Currently Working:**
- Virtual DB Layer (Phases 1-3 implementation)
- SQL Agent integration
- Natural language to SQL conversion
- Query parsing (WHERE, LIKE, OR, IN, etc.)
- All 40/40 tests passing

### ❌ **NOT Working:**
- Real Gmail connection (MCP server issue)
- Real Slack connection (MCP server issue)
- MCP Data Agent (same issue)

### ⚠️ **Workaround Available:**
- Use mock data for testing
- All Virtual DB functionality works with mocked ComposeIOToolkit

---

## 🎯 Recommended Path Forward

### **For Testing/Development:**
Use **Option 3 (Mock)** to test the Virtual DB layer without needing a real MCP server.

### **For Production:**
Get the correct MCP server URL from your team (**Option 1**) or set up a local MCP server (**Option 2**).

---

## 📝 Questions to Ask Your Team

1. **"Is there a separate MCP Gateway server?"**
   - If yes, what's the URL?
   - Is it different from `https://api.openanalyst.com`?

2. **"Do we have a Compose-U or MCP Gateway Docker image?"**
   - If yes, what's the image name on Docker Hub?
   - What environment variables does it need?

3. **"How do I authenticate with Gmail/Slack?"**
   - Do I need separate OAuth credentials?
   - Are they configured on the MCP server side?

4. **"Can I use the Virtual DB layer without real MCP connection?"**
   - Is mock data acceptable for testing?
   - When will real MCP access be available?

---

## 🔍 Debug Commands

Test the connection after making changes:

```bash
# Test from inside container
docker compose exec agent-os python -c "
from tools.compose_io_toolkit import ComposeIOToolkit
toolkit = ComposeIOToolkit()
print(toolkit.check_integration_status('gmail'))
"

# Check logs
docker compose logs agent-os | grep -i "mcp\|compose\|gmail"

# Check environment variables
docker compose exec agent-os env | grep -i "compose\|mcp"
```

---

## ✅ Next Steps

1. ✅ Environment variables fixed in [compose.yaml](compose.yaml)
2. ⏳ Restart Docker: `docker compose restart agent-os`
3. ⏳ Choose which solution to implement (Option 1, 2, 3, or 4)
4. ⏳ Test the connection again

---

**Status:** 🔧 DIAGNOSED - Awaiting user decision on which solution to implement
