# MCP Connection — How It Actually Works

This document explains exactly how the system establishes a connection to external providers (Gmail, Google Analytics, Slack, Google Docs) via the ComposeIO gateway — including every secret, every endpoint, every token, and the full auth flow.

---

## What Is ComposeIO?

ComposeIO (also called Compose-U internally) is the **middleware gateway** that sits between our system and external APIs like Gmail or Google Analytics. Instead of talking to Gmail's API directly, we talk to ComposeIO and it handles:
- OAuth connections with the external provider on behalf of the user
- Token storage and refresh
- Action execution (fetch emails, run GA reports, etc.)
- Rate limiting and retries

Our system never stores Gmail tokens. ComposeIO stores them and executes actions using them.

---

## Secrets and Credentials Used

### 1. `OA_JWT_SECRET_KEY`
```
OA2026IntegrationMarketplaceSecretKey9X7mP3nQ5wR8tY2jK6hL4vB1zN
```
- A **shared secret** between our backend and the ComposeIO gateway
- Used only in **legacy / local testing** mode
- Used to sign JWTs so ComposeIO trusts our requests
- Algorithm: **HS256**
- Token lifetime: **60 seconds** (short-lived, regenerated on every request)

### 2. `access_token` (Primary Mode)
- This is the user's own **OpenAnalyst access token** — the same token they use to log into the OpenAnalyst platform
- Passed from the frontend chat request all the way down to ComposeIO
- When this is available, the system uses it directly — no JWT generation needed
- This enables true **per-user authentication** so each user only sees their own data

### 3. `MCP_SERVER_URL`
```
https://api.openanalyst.com/integrations
```
- The base URL for all ComposeIO API calls
- All endpoints are built by appending paths to this base

---

## Two Authentication Modes

### Mode 1: access_token (Live / Production)
When a real user makes a request, their OpenAnalyst access token is passed through:

```
User logs in to OpenAnalyst
    → Frontend sends access_token with every chat request
    → Backend passes access_token to ComposeIOToolkit
    → ComposeIO receives: Authorization: Bearer <access_token>
    → ComposeIO uses this to identify the user
    → Actions execute with that user's connected accounts
```

Headers sent to ComposeIO:
```
Authorization: Bearer <user_access_token>
x-auth-source: desktop
Content-Type: application/json
```

### Mode 2: JWT Generation (Legacy / Testing)
When no access_token is available (e.g. local testing scripts), the system generates a JWT:

```
1. Take secret key:    OA2026IntegrationMarketplaceSecretKey9X7mP3nQ5wR8tY2jK6hL4vB1zN
2. Build JWT payload:
   {
     "user_id": "anant-openanalyst",
     "email": "anant.b@openanalyst.com",
     "iat": <now - 5 seconds>,         ← backdated for clock skew
     "exp": <now + 60 seconds>,        ← 60-second expiry
     "iss": "openanalyst-desktop"      ← issuer claim
   }
3. Sign with HS256 algorithm
4. Result: eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...

Headers sent to ComposeIO:
Authorization: Bearer <generated_jwt>
Content-Type: application/json
```

The JWT expires in 60 seconds. A fresh token is generated before every HTTP request.

---

## All ComposeIO Endpoints

Every API call is built on top of the base URL:
```
https://api.openanalyst.com/integrations
```

### 1. Check Connection Status
```
GET /api/integrations/{provider}/status

Example:
GET https://api.openanalyst.com/integrations/api/integrations/gmail/status

Response (connected):
{ "status": "active" }

Response (not connected):
{ "status": "not_connected" }

Response (pending):
{ "status": "pending", "message": "Integration pending. Please connect." }
```
Used before executing any action to see if the user has already connected their Gmail/Slack/etc.

---

### 2. Get Connection (OAuth) Link
```
POST /api/integrations/connect

Request body:
{
  "provider": "gmail",
  "redirect_url": "https://openanalyst.com/callback"
}

Response (new connection needed):
{
  "auth_url": "https://accounts.google.com/o/oauth2/auth?client_id=...&scope=...&redirect_uri=..."
}

Response (already connected):
{
  "status": "already_connected"
}
```
This is how ComposeIO generates the OAuth link. The user clicks the `auth_url`, logs into Google, authorizes access, and ComposeIO stores the tokens. Our system never sees the OAuth tokens.

---

### 3. Disconnect Integration
```
POST /api/integrations/disconnect

Request body:
{
  "provider": "gmail"
}

Response:
{
  "success": true
}
```
Removes the user's stored OAuth tokens from ComposeIO for that provider.

---

### 4. List Available Actions for a Provider
```
GET /api/tools/{provider}/actions

Example:
GET https://api.openanalyst.com/integrations/api/tools/gmail/actions

Response:
[
  { "name": "GMAIL_FETCH_EMAILS", "description": "..." },
  { "name": "GMAIL_SEND_EMAIL", "description": "..." },
  ...
]
```
Lists all actions available for a connected provider. Results are cached in memory to avoid repeated calls.

---

### 5. Execute an Action
```
POST /api/tools/execute

Request body:
{
  "provider": "gmail",
  "action": "GMAIL_FETCH_EMAILS",
  "params": {
    "q": "is:unread",
    "max_results": 10
  }
}

Response (success):
{
  "success": true,
  "result": {
    "messages": [...],
    "nextPageToken": "abc123"
  }
}

Response (failure):
{
  "success": false,
  "error": "User not connected to gmail"
}
```
This is the core endpoint. Every data fetch (emails, GA reports, Slack messages) goes through this endpoint.

---

## Full Connection Flow — First Time User

```
Step 1: User asks "Show me my emails"
         |
         v
Step 2: System calls GET /api/integrations/gmail/status
         Response: { "status": "not_connected" }
         |
         v
Step 3: System calls POST /api/integrations/connect
         Body: { "provider": "gmail", "redirect_url": "https://openanalyst.com/callback" }
         Response: { "auth_url": "https://accounts.google.com/o/oauth2/auth?..." }
         |
         v
Step 4: System returns the auth_url to the user
         Message: "Please connect Gmail first: https://accounts.google.com/..."
         |
         v
Step 5: User clicks the link
         → Browser opens Google's OAuth consent screen
         → User selects their Google account
         → User approves permissions (read mail, send mail, etc.)
         → Google redirects to: https://openanalyst.com/callback?code=<auth_code>
         |
         v
Step 6: ComposeIO receives the callback
         → Exchanges auth_code for access_token + refresh_token
         → Stores tokens securely for this user
         → Marks status as "active" for this user + provider
         |
         v
Step 7: User tries again: "Show me my emails"
         → GET /api/integrations/gmail/status → { "status": "active" }
         → POST /api/tools/execute → returns emails
```

---

## Full Data Fetch Flow — Connected User

```
User: "Show me my unread emails"
         |
         v
1. Auth header built:
   Mode A (production): Authorization: Bearer <user_access_token>
   Mode B (testing):    Authorization: Bearer <generated_jwt>
         |
         v
2. POST https://api.openanalyst.com/integrations/api/tools/execute
   Body:
   {
     "provider": "gmail",
     "action": "GMAIL_FETCH_EMAILS",
     "params": { "q": "is:unread", "max_results": 100 }
   }
         |
         v
3. ComposeIO receives the request
   → Verifies the token (checks against OpenAnalyst auth)
   → Looks up stored Gmail OAuth token for this user
   → Calls Gmail API: GET https://gmail.googleapis.com/gmail/v1/users/me/messages?q=is:unread
   → Returns the response
         |
         v
4. Response comes back:
   {
     "success": true,
     "result": {
       "data": {
         "messages": [...47 email objects...],
         "nextPageToken": "xyz"
       }
     }
   }
         |
         v
5. If nextPageToken exists → fetch next page (adds pageToken param)
   Keep looping until no more pages or max_messages reached
         |
         v
6. All messages collected → loaded into Doltgres database
```

---

## Retry Logic on Failed Requests

If ComposeIO returns a `401` (unauthorized) or `429` (rate limit), the system retries:

```
Attempt 1 → fails with 401/429
  Wait: 2 seconds
Attempt 2 → fails with 401/429
  Wait: 4 seconds
Attempt 3 → fails with 401/429
  Wait: 6 seconds
Give up → return last response
```

On each retry, a **fresh JWT is generated** (in legacy mode) so the token is never stale.
All requests use a **60 second timeout** per individual HTTP call.

---

## Response Size Handling

ComposeIO can return very large responses (e.g. thousands of emails). The system handles this in two ways:

**Hard limit:** 100,000 characters (~25,000 tokens). If the response exceeds this, smart truncation kicks in:
1. Finds the array inside the response (e.g. `messages`)
2. Keeps adding items one by one until the limit would be exceeded
3. Returns as many complete items as fit, with a `_truncated: true` flag
4. If truncation fails → returns an error asking the user to reduce `max_results`

---

## Available Providers and Their Actions

### Gmail
| Action | What It Does | Required Params |
|---|---|---|
| `GMAIL_FETCH_EMAILS` | Search and retrieve emails | none (optional: q, max_results) |
| `GMAIL_GET_EMAIL_STATS` | Get count/stats without full content | none |
| `GMAIL_SEND_EMAIL` | Send an email | to, subject, body |
| `GMAIL_READ_EMAIL` | Read a specific email by ID | message_id |
| `GMAIL_DELETE_EMAIL` | Move email to trash | message_id |

### Google Analytics 4
| Action | What It Does | Required Params |
|---|---|---|
| `GOOGLE_ANALYTICS_GET_REALTIME_DATA` | Live active users + events | none |
| `GOOGLE_ANALYTICS_GENERATE_CUSTOM_REPORT` | Historical report with any metrics/dimensions | start_date, end_date |
| `GOOGLE_ANALYTICS_TRACK_EVENT` | Send a custom event to GA4 | event_name |
| `GOOGLE_ANALYTICS_SET_USER_PROPERTY` | Set a user property | property_name, property_value |

### Slack
| Action | What It Does | Required Params |
|---|---|---|
| `SLACK_SEND_MESSAGE` | Send a message to a channel | channel, text |
| `SLACK_LIST_CHANNELS` | List all channels in workspace | none |
| `SLACK_READ_MESSAGES` | Read messages from a channel | channel |

### Google Docs
| Action | What It Does | Required Params |
|---|---|---|
| `GOOGLEDOCS_LIST_DOCUMENTS` | List all documents | none |
| `GOOGLEDOCS_READ_DOCUMENT` | Read content of a document | document_id |
| `GOOGLEDOCS_CREATE_DOCUMENT` | Create a new document | title |

---

## Gmail Search Query Reference

When calling `GMAIL_FETCH_EMAILS`, the `q` parameter follows standard Gmail search syntax:

| Filter | Meaning |
|---|---|
| `in:sent` | Sent emails |
| `in:inbox` | Inbox emails |
| `is:unread` | Unread emails |
| `is:read` | Read emails |
| `from:user@example.com` | From a specific sender |
| `to:user@example.com` | To a specific recipient |
| `subject:keyword` | Subject contains keyword |
| `after:2026/01/01` | After a specific date |
| `before:2026/01/31` | Before a specific date |
| `is:unread after:2026/02/01` | Combine filters with a space (AND logic) |

---

## Environment Variables Summary

| Variable | Value | Purpose |
|---|---|---|
| `MCP_SERVER_URL` | `https://api.openanalyst.com/integrations` | ComposeIO gateway base URL |
| `OA_JWT_SECRET_KEY` | `OA2026IntegrationMarketplace...` | Signs JWTs for legacy/test auth |
| `COMPOSIO_USER_ID` | `anant-openanalyst` | Default user ID for legacy mode |
| `COMPOSIO_USER_EMAIL` | `anant.b@openanalyst.com` | Default email for legacy mode |
| `USE_MOCK_MCP` | `false` | If true, returns fake data (for testing without credentials) |
| `GA_PROPERTY_ID` | `521729668` | Default GA4 property for local testing only |
| `OA_WEB_URL` | `https://web.openanalyst.com` | Used in OAuth redirect URLs |
| `TOKEN_CACHE_TTL` | `600` | Token cache time-to-live in seconds |
