# Smart OAuth Link Detection

## Overview

The agent now intelligently detects when users ask for connection/OAuth links and automatically provides them, eliminating the need for users to navigate through complex setup instructions.

**Date:** 2026-01-28
**Status:** ✅ Active

---

## The Problem (Before)

### User Flow Was Tedious

**User:** "fetch my emails"
**Agent:** "Gmail is not connected. You need to configure OAuth..."

**User:** "okay, give me the connection link"
**Agent:** *Long generic instructions about environment variables, OAuth setup, platform settings, etc.*

❌ **Result:** User gets frustrated with generic instructions instead of direct action link

---

## The Solution (After)

### Intelligent Link Detection

The agent now:
1. **Detects connection requests** - Understands phrases like "give me the connection link", "how to connect", etc.
2. **Checks integration status** - Automatically queries MCP Gateway for connection state
3. **Returns direct OAuth URL** - Provides clickable link immediately
4. **Includes in API response** - Frontend can display "Connect" button automatically

---

## How It Works

### Detection Patterns

The system detects these phrases in user messages:

```python
asking_for_connection = [
    "connection link",
    "connect link",
    "oauth link",
    "auth link",
    "authorization link",
    "how to connect",
    "how do i connect",
    "give me the link" (+ "connect"/"oauth"),
    "show me the link" (+ "connect"/"oauth"),
]
```

### Smart Provider Detection

**Step 1: Try to detect from message**
```
User: "give me the gmail connection link"
→ Detected: gmail
```

**Step 2: Check all common providers if not found**
```
User: "okay, give me the connection link"  # Generic request
→ Checks: gmail, slack, google_calendar
→ Finds first unconnected one
→ Returns that OAuth link
```

---

## Example Flows

### Flow 1: Explicit Provider Mention

**Request:**
```json
{
    "message": "give me the gmail connection link",
    "session_id": "abc-123"
}
```

**Response:**
```json
{
    "response": "Here's your Gmail connection link:\n\nhttps://api.openanalyst.com/integrations/oauth/connect?provider=gmail&token=...\n\nClick this link to authorize access to your Gmail account.",
    "action_required": {
        "type": "oauth_connect",
        "provider": "gmail",
        "provider_name": "Gmail",
        "auth_url": "https://api.openanalyst.com/integrations/oauth/connect?provider=gmail&token=...",
        "instructions": "Click 'Connect Gmail' to authorize access"
    }
}
```

### Flow 2: Generic Connection Request

**Conversation:**
```
User: "fetch my emails"
Agent: "Gmail is not connected..."

User: "okay, give me the connection link"
```

**Response:**
```json
{
    "response": "Here's your Gmail connection link:\n\nhttps://...",
    "action_required": {
        "type": "oauth_connect",
        "provider": "gmail",
        "auth_url": "https://..."
    }
}
```

**How it works:**
- No explicit provider in "give me the connection link"
- System checks gmail → Status: "not_connected"
- Returns Gmail OAuth URL

### Flow 3: Already Connected

**Request:**
```json
{
    "message": "how do i connect gmail"
}
```

**Response (if already connected):**
```json
{
    "response": "Your Gmail account is already connected! You can start querying your data.",
    "action_required": null
}
```

---

## API Response Format

### Standard Response

```json
{
    "project_id": "project-123",
    "user_id": "user-456",
    "message": "give me the connection link",
    "response": "Here's your Gmail connection link:\n\n[URL]\n\nClick to authorize...",
    "timestamp": "2026-01-28T13:10:00",
    "session_id": "session-789",
    "action_required": {
        "type": "oauth_connect",
        "provider": "gmail",
        "provider_name": "Gmail",
        "auth_url": "https://api.openanalyst.com/integrations/oauth/connect?provider=gmail&redirect_url=...",
        "instructions": "Click 'Connect Gmail' to authorize access"
    }
}
```

### Frontend Usage

```javascript
// React example
if (response.action_required?.type === 'oauth_connect') {
    const { provider_name, auth_url } = response.action_required;

    // Show connect button
    return (
        <div>
            <p>{response.response}</p>
            <button onClick={() => window.open(auth_url, '_blank')}>
                Connect {provider_name}
            </button>
        </div>
    );
}
```

---

## Benefits

### 1. Improved User Experience
- **One-click access** to OAuth URLs
- No navigation through settings
- Immediate action, no confusion

### 2. Context-Aware
- Understands user intent
- Checks actual connection status
- Provides relevant provider link

### 3. Frontend Integration
- `action_required` field for programmatic access
- Can display custom UI (buttons, modals)
- Consistent API response format

### 4. Reduced Support Burden
- Less "how do I connect?" questions
- Direct links eliminate confusion
- Self-service connection flow

---

## Supported Providers

| Provider | Detected Keywords | OAuth Endpoint |
|----------|-------------------|----------------|
| Gmail | email, emails, gmail, inbox | `/oauth/connect?provider=gmail` |
| Slack | slack, message, channel | `/oauth/connect?provider=slack` |
| Google Calendar | calendar, meeting, event | `/oauth/connect?provider=google_calendar` |

---

## Implementation Details

### File Modified

**[api/v1/chat.py](api/v1/chat.py)** (lines 330-380)

### Key Logic

```python
# Detect if user is asking for connection link
asking_for_connection = any([
    "connection link" in user_message_lower,
    "oauth link" in user_message_lower,
    "how to connect" in user_message_lower,
    # ... more patterns
])

if asking_for_connection:
    # Try to detect provider from message
    required_provider = integration_service.detect_required_integration(body.message)

    # If not found, check all common providers
    if not required_provider:
        for provider in ["gmail", "slack", "google_calendar"]:
            status = check_integration_status(provider, access_token)
            if status == "not_connected":
                required_provider = provider
                break

    if required_provider:
        # Generate OAuth URL
        action_required = create_oauth_action(required_provider, access_token)

        # Override agent response with direct link
        response_content = f"Here's your {provider} connection link:\n\n{auth_url}\n\n..."
```

---

## Testing

### Test 1: Direct Provider Request

```bash
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Project-ID: test-project" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "give me the gmail connection link"
  }'
```

**Expected:**
- ✅ Returns Gmail OAuth URL
- ✅ Includes `action_required` with type `oauth_connect`
- ✅ Response text contains clickable URL

### Test 2: Generic Connection Request

```bash
# First request - trigger "not connected" detection
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "fetch my emails",
    "session_id": "test-session"
  }'

# Second request - ask for link
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "okay, give me the connection link",
    "session_id": "test-session"
  }'
```

**Expected:**
- ✅ Detects Gmail needed from context
- ✅ Returns Gmail OAuth URL
- ✅ No generic instructions

### Test 3: Already Connected

```bash
# Connect Gmail first, then:
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "how do i connect gmail"
  }'
```

**Expected:**
- ✅ Detects Gmail already connected
- ✅ Returns "already connected" message
- ✅ No OAuth URL in response

---

## Edge Cases Handled

### 1. Multiple Unconnected Providers
**Scenario:** Gmail and Slack both not connected, user says "give me the connection link"

**Behavior:** Returns first unconnected provider found (Gmail) with OAuth URL

**Reason:** User likely wants to connect the most commonly used integration first

### 2. Unknown Provider
**Scenario:** User mentions unsupported provider like "twitter"

**Behavior:** Falls back to agent's natural response about supported integrations

### 3. MCP Gateway Error
**Scenario:** Cannot reach MCP Gateway to check status

**Behavior:** Logs error, returns generic response instead of OAuth URL

### 4. Invalid Access Token
**Scenario:** User's token expired or invalid

**Behavior:** OAuth URL generation fails gracefully, agent provides instructions

---

## Logging

### Log Messages

```
INFO - 🔗 User requesting connection link directly
INFO - Provider not detected in message, checking all common providers
INFO - Found unconnected provider: gmail
INFO - 📊 Integration status for gmail: {'status': 'not_connected'}
INFO - 🔗 Generating OAuth URL for gmail
INFO - ✅ Direct OAuth URL provided to user
```

### Debug Mode

Enable detailed logging:
```bash
docker logs text2sql-app -f | grep "OAuth\|connection\|integration"
```

---

## Future Enhancements

### Potential Improvements

1. **Session Context Memory**
   - Remember which integration user tried to use
   - Automatically suggest that integration's OAuth link
   - Example: User asks "fetch emails" → fails → says "connect" → auto-suggests Gmail

2. **Multiple Provider Links**
   - If multiple providers unconnected
   - Offer all OAuth links at once
   - User picks which to connect first

3. **Deep Linking**
   - OAuth URL includes redirect back to chat
   - User returns to exact conversation after connecting
   - Seamless flow

4. **Connection Status in Chat**
   - Show connection badges in UI
   - Visual indicator: 🟢 Gmail connected, 🔴 Slack not connected
   - Click to connect/disconnect

5. **Smart Reconnection**
   - Detect expired tokens
   - Automatically prompt for reconnection
   - "Your Gmail connection expired, reconnect?"

---

## Related Documentation

- [OAuth Enhancement Complete](OAUTH_ENHANCEMENT_COMPLETE.md) - Initial OAuth URL generation
- [Frontend Session Implementation](FRONTEND_SESSION_IMPLEMENTATION.md) - Session management
- [Integration Service](services/integration_service.py) - OAuth URL generation logic
- [Chat Endpoint](api/v1/chat.py) - Smart detection implementation

---

## Summary

The agent is now **smart about OAuth connections**:
- ✅ Detects connection requests automatically
- ✅ Returns direct OAuth URLs, not generic instructions
- ✅ Works with explicit and implicit provider mentions
- ✅ Checks actual connection status from MCP Gateway
- ✅ Provides structured `action_required` for frontend UIs

**User Experience:**
```
Before: "You need to configure OAuth... check settings..."
After:  "Here's your Gmail connection link: [URL]"
```

---

**Last Updated:** 2026-01-28
**Status:** ✅ Production Ready
**Impact:** High - Dramatically improves connection UX
