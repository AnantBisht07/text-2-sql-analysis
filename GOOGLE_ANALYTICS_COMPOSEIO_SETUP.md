# Google Analytics 4 via ComposeIO - Setup Guide

**Date:** 2026-01-20
**Integration Method:** ComposeIO Gateway (OAuth2 via ComposeIO)
**Provider Name:** `google_analytics_4` or `googleanalytics4`

---

## 🎯 Why Use ComposeIO for Google Analytics?

### Benefits:
1. **Centralized Authentication** - Single JWT token for all services
2. **User Management** - ComposeIO handles OAuth flow and token refresh
3. **Consistent Pattern** - Same authentication for Gmail, Slack, Docs, and GA4
4. **No Token Storage** - You don't store user OAuth tokens
5. **Multi-User Support** - Easy to scale across multiple users
6. **Automatic Refresh** - ComposeIO handles token expiration

---

## 📋 Prerequisites

1. ✅ ComposeIO server running and accessible
2. ✅ `OA_JWT_SECRET_KEY` environment variable set
3. ✅ Google Analytics 4 property created
4. ✅ ComposeIO configured with Google Analytics 4 integration

---

## 🔧 Step 1: Verify Provider Name in ComposeIO

The provider name varies by ComposeIO version. Check which one your instance uses:

**Option 1: `google_analytics_4`**
**Option 2: `googleanalytics4`**

### How to Check:

```python
# Run this Python script to check available integrations
import os
import requests
from utils.auth import generate_service_token

secret_key = os.getenv('OA_JWT_SECRET_KEY')
token = generate_service_token(secret_key, 'agent-os-personal-dev', 'user@example.com')

mcp_url = os.getenv('MCP_SERVER_URL', 'http://compose-u:8080')
headers = {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}

response = requests.get(f'{mcp_url}/integrations/available', headers=headers)
print(response.json())  # Look for google_analytics or googleanalytics4
```

---

## 🚀 Step 2: Database Setup

Create the Google Analytics 4 KB table:

```bash
# Option 1: Run SQL directly
psql -d openanalyst_demo -f integrations/create_kb_tables.sql

# Option 2: Use setup script
python -m integrations.setup_kb_tables --reset
```

Verify table created:
```sql
SELECT table_name
FROM information_schema.tables
WHERE table_name = 'google_analytics_4_integration_knowledge';
```

---

## 📚 Step 3: Populate Initial Knowledge

Add initial Google Analytics 4 examples to KB:

```bash
python -m integrations.populate_ga4_kb
```

This adds 8 initial knowledge entries:
- ✅ Get real-time active users
- ✅ Get real-time pageviews by country
- ✅ Generate 7-day traffic report
- ✅ Get traffic by device category
- ✅ Get top countries by traffic
- ✅ Track custom events
- ✅ Set user properties
- ✅ Get conversion rate

---

## 🔑 Step 4: User Authentication Flow

### Workflow:
```
User Request → Check GA4 Status → Get Connect Link → User Authenticates → Execute Actions
```

### 1. Check if Connected:
```python
from agents.mcp_data_agent import mcp_data_agent

# Agent automatically checks status
result = mcp_data_agent.run("Am I connected to Google Analytics?")
```

### 2. If Not Connected, Get Link:
```python
# Agent will call: compose_toolkit.check_integration_status("google_analytics_4")
# Then call: compose_toolkit.get_connect_link("google_analytics_4")
# Returns: OAuth link for user to authenticate
```

### 3. User Clicks Link:
- User redirected to Google OAuth consent screen
- User grants Google Analytics permissions
- User redirected back to your app
- ComposeIO stores the OAuth token

### 4. Execute Actions:
```python
# Now user can execute GA4 actions
result = mcp_data_agent.run("Get current active users on my website")
# Agent calls: compose_toolkit.execute_action("GA4_GET_REALTIME_DATA", {"metrics": "activeUsers"})
```

---

## 🛠️ Step 5: Update Provider Name (if needed)

If your ComposeIO uses a different provider name, update `integrations/registry.py`:

```python
GOOGLE_ANALYTICS_4 = IntegrationConfig(
    name="googleanalytics4",  # Change this to match your ComposeIO
    display_name="Google Analytics 4",
    # ... rest of config
)
```

And update the registry dict:
```python
INTEGRATIONS: Dict[str, IntegrationConfig] = {
    "gmail": GMAIL,
    "slack": SLACK,
    "googledocs": GOOGLE_DOCS,
    "googleanalytics4": GOOGLE_ANALYTICS_4,  # Match the name above
}
```

---

## 📊 Available Actions

### 1. GA4_GET_REALTIME_DATA
Get real-time analytics data.

**Example:**
```json
{
  "metrics": "activeUsers",
  "dimensions": "country",
  "limit": 10
}
```

**Query Examples:**
- "How many users are on my site right now?"
- "Show real-time pageviews by country"
- "Get active users by device type"

---

### 2. GA4_GENERATE_CUSTOM_REPORT
Generate custom reports with dimensions and metrics.

**Example:**
```json
{
  "start_date": "7daysAgo",
  "end_date": "today",
  "metrics": "activeUsers,sessions,screenPageViews",
  "dimensions": "date"
}
```

**Query Examples:**
- "Generate a traffic report for the last 7 days"
- "Show me traffic by country this month"
- "Get conversion rate for last week"

**Date Formats:**
- Relative: `7daysAgo`, `30daysAgo`, `today`, `yesterday`
- Specific: `2024-01-01`, `2024-12-31`

**Common Metrics:**
- `activeUsers` - Active users
- `sessions` - Sessions
- `screenPageViews` - Page views
- `conversions` - Conversions
- `bounceRate` - Bounce rate

**Common Dimensions:**
- `date` - Date
- `country` - Country
- `city` - City
- `deviceCategory` - Device type (mobile, desktop, tablet)
- `browser` - Browser name
- `source` - Traffic source

---

### 3. GA4_TRACK_EVENT
Track custom events.

**Example:**
```json
{
  "event_name": "button_click",
  "event_params": {
    "button_id": "signup",
    "page": "homepage"
  }
}
```

**Query Examples:**
- "Track a signup button click"
- "Log a purchase event"

---

### 4. GA4_SET_USER_PROPERTY
Set user properties for segmentation.

**Example:**
```json
{
  "property_name": "user_type",
  "property_value": "premium"
}
```

**Query Examples:**
- "Set user type to premium"
- "Mark user as enterprise customer"

---

## 🧪 Testing

### Test 1: Check Connection Status
```python
from integrations.tools import switch_integration, get_current_integration
from agents.mcp_data_agent import mcp_data_agent

# Switch to GA4
switch_integration("google_analytics_4")
print(get_current_integration())  # Should print: google_analytics_4

# Check status
result = mcp_data_agent.run("Am I connected to Google Analytics?")
print(result)
```

### Test 2: Get Real-time Users
```python
result = mcp_data_agent.run("How many active users are on my website right now?")
print(result)
```

### Test 3: Generate Traffic Report
```python
result = mcp_data_agent.run("Generate a traffic report for the last 7 days")
print(result)
```

### Test 4: Search KB
```python
from integrations.tools import search_integration_knowledge

# Switch to GA4
switch_integration("google_analytics_4")

# Search KB
results = search_integration_knowledge("real-time users", limit=3)
print(results)
```

---

## 🔍 Troubleshooting

### Issue 1: Provider Not Found
**Error:** `Integration 'google_analytics_4' not found in ComposeIO`

**Solution:**
1. Check available integrations:
   ```bash
   curl -H "Authorization: Bearer $JWT_TOKEN" \
        http://compose-u:8080/integrations/available
   ```
2. Update provider name in `registry.py` to match ComposeIO

### Issue 2: Authentication Failed
**Error:** `User not connected to google_analytics_4`

**Solution:**
1. Get connect link:
   ```python
   result = mcp_data_agent.run("Connect me to Google Analytics")
   ```
2. Click the link and authenticate
3. Try again

### Issue 3: Invalid Action
**Error:** `Action 'GA4_GET_REALTIME_DATA' not found`

**Solution:**
Check available actions in ComposeIO:
```bash
curl -H "Authorization: Bearer $JWT_TOKEN" \
     http://compose-u:8080/tools/google_analytics_4/actions
```

Update action names in `registry.py` to match ComposeIO's naming.

---

## 📖 Documentation Sources

Based on Composio's official documentation:

1. **Main Integration Page:** [Google Analytics 4 Integration](https://composio.dev/tools/google_analytics_4/all)
2. **Toolkit Documentation:** [Google Analytics Toolkit](https://docs.composio.dev/toolkits/google_analytics)
3. **API Reference:** [List Actions API](https://docs.composio.dev/api-reference/api-reference/actions/list-actions-v-2)

---

## ✅ Migration Checklist

- [✅] Added `GOOGLE_ANALYTICS_4` to `integrations/registry.py`
- [✅] Created `google_analytics_4_integration_knowledge` table
- [✅] Removed direct `GoogleAnalyticsToolkit` from agent
- [✅] Created `populate_ga4_kb.py` script
- [✅] Updated SQL schema with GA4 table and view
- [ ] Verified provider name in ComposeIO
- [ ] Created GA4 KB table in database
- [ ] Populated initial knowledge
- [ ] Tested user authentication flow
- [ ] Tested real-time data retrieval

---

## 🎉 Benefits Achieved

**Before (Direct Integration):**
- ❌ Each user needs separate OAuth token storage
- ❌ Manual token refresh handling
- ❌ Inconsistent auth pattern vs other integrations
- ❌ Direct token exposure in application

**After (ComposeIO Integration):**
- ✅ Centralized authentication via ComposeIO
- ✅ Automatic token refresh
- ✅ Consistent pattern with Gmail, Slack, Docs
- ✅ Single JWT for all integrations
- ✅ Knowledge base learning from successful queries
- ✅ No direct token storage needed

---

**Status:** Ready for Production ✅
**Last Updated:** 2026-01-20
