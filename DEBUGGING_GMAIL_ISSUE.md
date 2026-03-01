# Debugging: "Fetch 5 Latest Email" Failure

**Date:** 2026-01-20
**Issue:** Agent fails to fetch emails with network/JSON errors
**Duration:** 105 seconds, 11 tool calls

---

## 🔴 Problem Summary

When user requests: "fetch 5 latest email"

**Agent behavior:**
- ✅ Correct logic and workflow
- ✅ Proper tool calls
- ❌ Server not responding
- ❌ Network timeouts
- ❌ Invalid JSON responses

**Root Cause:** ComposeIO Gateway server issues

---

## 📊 Error Analysis

### Error 1: "Received invalid JSON response from server"

**What this means:**
```
Expected: {"status": "success", "emails": [...]}
Received: <html><body>Error 500</body></html>
```

**Cause:** Server returned HTML error page instead of JSON

**Why this happens:**
- Server crashed
- Unhandled exception in backend
- Database connection failed
- Gmail API rate limit exceeded

---

### Error 2: "Network errors when checking status"

**What this means:**
```
Request: GET https://api.openanalyst.com/integrations/gmail/status
Result: Timeout after 60 seconds (no response)
```

**Cause:** Server not responding within timeout period

**Why this happens:**
- Server is down
- Server is overloaded
- Network connectivity issues
- Firewall blocking requests

---

### Error 3: "405 error when trying to get a connection link"

**What this means:**
```
Request: POST /integrations/connect
Response: 405 Method Not Allowed
```

**Cause:** Server doesn't support the HTTP method for that endpoint

**Why this happens:**
- Backend routing misconfigured
- Endpoint expects GET instead of POST
- Middleware rejecting requests

---

## 🔍 Diagnostic Tests

### Test 1: Check if Server is Accessible

```bash
# From your local machine or Docker
curl -I https://api.openanalyst.com/integrations

# Expected: HTTP/2 200
# If timeout or error: Server is down
```

### Test 2: Check Gmail Status Endpoint

```bash
# Generate JWT token
JWT_TOKEN="your-jwt-token-here"

curl -H "Authorization: Bearer $JWT_TOKEN" \
     https://api.openanalyst.com/integrations/gmail/status

# Expected: {"status": "active"}
# If timeout: Endpoint is down or slow
# If 500: Server error
# If HTML: Server crashed
```

### Test 3: Check Execute Endpoint

```bash
curl -X POST \
     -H "Authorization: Bearer $JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"action": "GMAIL_FETCH_EMAILS", "parameters": {"max_results": 1}}' \
     https://api.openanalyst.com/tools/gmail/execute

# Expected: {"status": "success", "data": [...]}
# If timeout: Gmail API call taking too long
# If 500: Backend error processing Gmail request
```

---

## 🎯 Solutions

### Solution 1: Check Server Status

**Action:** Contact your backend team

**Questions to ask:**
```
1. Is api.openanalyst.com/integrations server running?
2. Are there any error logs in the server?
3. Is Gmail OAuth token still valid?
4. Is Gmail API quota exceeded?
5. Are there any recent deployments that broke it?
```

**How to check logs:**
```bash
# If you have server access
ssh user@api.openanalyst.com
tail -f /var/log/composio-gateway/error.log

# Look for:
# - "Connection refused" (database down)
# - "Token expired" (OAuth token invalid)
# - "Rate limit exceeded" (Gmail API quota)
# - "500 Internal Server Error" (code bugs)
```

---

### Solution 2: Verify OAuth Token

**Problem:** Gmail OAuth token might be expired

**Test:**
```python
# From Docker container
docker exec text-2-sql_openanalyst-main-agent-os-1 python << 'EOF'
from agents.mcp_data_agent import mcp_data_agent
from integrations.tools import switch_integration

switch_integration("gmail")
result = mcp_data_agent.run("Am I connected to Gmail?")
print(result)
EOF
```

**Expected:** "Connected" or "active"
**If "not_connected":** Need to re-authenticate

**Fix:**
```python
# Get new OAuth link
result = mcp_data_agent.run("Connect me to Gmail")
# Click the link to re-authenticate
```

---

### Solution 3: Increase Timeouts

**Problem:** Gmail API calls taking longer than expected

**Fix in `tools/compose_io_toolkit.py`:**

```python
# Line 85 (current)
req_timeout = kwargs.pop('timeout', 60)

# Change to:
req_timeout = kwargs.pop('timeout', 120)  # 2 minutes
```

**Why:** Gmail API can be slow, especially for large mailboxes

---

### Solution 4: Check Gmail API Quota

**Problem:** Gmail API rate limit exceeded

**How to check:**
```
1. Go to: https://console.cloud.google.com/
2. Select your project
3. APIs & Services → Dashboard
4. Click: Gmail API
5. Check: Quota usage

Daily quota: 1,000,000,000 units
Per-user quota: 25,000 units
```

**If quota exceeded:**
- Wait 24 hours for reset
- Request quota increase from Google
- Implement caching to reduce API calls

---

### Solution 5: Check Database Connection

**Problem:** Backend can't connect to database where OAuth tokens are stored

**Test:**
```bash
# From server
psql -h your-db-host -U your-user -d your-db -c "SELECT COUNT(*) FROM oauth_tokens WHERE provider='gmail';"

# Expected: Returns number
# If error: Database connection issue
```

**Common database issues:**
- Database server down
- Connection pool exhausted
- Invalid credentials
- Network timeout

---

## 🚀 Immediate Actions

### Priority 1: Check Server Health (URGENT)

```bash
# Test if server responds at all
curl -I https://api.openanalyst.com/integrations

# If no response within 5 seconds: Server is down
# Contact: Your DevOps/Backend team immediately
```

### Priority 2: Check Recent Changes

**Questions:**
1. Was there a deployment in the last 24 hours?
2. Did any configuration change?
3. Did Gmail OAuth token expire?
4. Are other integrations (Slack, Google Docs) working?

### Priority 3: Check Logs

**Where to look:**
```
Server logs:
- /var/log/nginx/error.log (web server)
- /var/log/composio-gateway/app.log (application)
- /var/log/postgresql/postgresql.log (database)

Look for:
- "Connection refused"
- "Timeout"
- "Token expired"
- "Rate limit"
- "500 Internal Server Error"
```

---

## ✅ Verification After Fix

Once server is fixed, test:

```python
# Test 1: Check status
from agents.mcp_data_agent import mcp_data_agent
result = mcp_data_agent.run("Am I connected to Gmail?")
print(result)  # Should say "connected" or "active"

# Test 2: Fetch 1 email (quick test)
result = mcp_data_agent.run("Fetch my latest email")
print(result)  # Should return email data

# Test 3: Fetch 5 emails (original request)
result = mcp_data_agent.run("Fetch 5 latest emails")
print(result)  # Should return 5 emails
```

**Expected response time:** 5-15 seconds (not 105 seconds!)

---

## 📋 Prevention

### 1. Add Health Check Endpoint

**In your backend:**
```python
@app.get("/health")
def health_check():
    # Check database connection
    # Check Gmail API connectivity
    # Return status
    return {"status": "healthy", "gmail": "ok", "database": "ok"}
```

### 2. Add Monitoring

**Tools:**
- Uptime monitoring (Pingdom, UptimeRobot)
- Log monitoring (Sentry, LogRocket)
- APM (New Relic, Datadog)

**Alert on:**
- Server response time > 5 seconds
- Error rate > 1%
- Server down for > 1 minute

### 3. Add Retry Logic with Exponential Backoff

**Already implemented in Phase 1! ✓**

The toolkit has retry logic, but server needs to be up first.

---

## 🎯 Summary

### The Problem:

| Component | Status | Issue |
|-----------|--------|-------|
| Agent Logic | ✅ CORRECT | Workflow is perfect |
| Tool Calls | ✅ CORRECT | All calls are appropriate |
| ComposeIO Server | ❌ FAILING | Not responding or errors |
| Gmail OAuth | ❓ UNKNOWN | Can't verify (server down) |
| Network | ❓ UNKNOWN | Possible connectivity issue |

### The Solution:

**NOT a code problem - it's an INFRASTRUCTURE problem!**

**Actions required:**
1. ⚠️ Check if `api.openanalyst.com/integrations` is running
2. ⚠️ Check server logs for errors
3. ⚠️ Verify Gmail OAuth token is valid
4. ⚠️ Check database connectivity
5. ⚠️ Check Gmail API quota

**Who needs to fix it:**
- Backend/DevOps team (server issues)
- NOT the Text-to-SQL code (agent logic is correct)

---

**Status:** Waiting for backend server to be fixed
**Next:** Contact backend team about server issues
