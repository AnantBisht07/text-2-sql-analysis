# ComposeIO Google Analytics - Available Actions & Queries

**Date**: 2026-02-11
**Provider**: `google_analytics`
**Connection Status**: ✅ Active (deepak.c@openanalyst.com)
**Property ID**: 21729668 (10x.in)

---

## ⚠️ Important Discovery

ComposeIO's `google_analytics` provider **does NOT support report-fetching actions**.

### Available Actions (Only 4)

Based on testing with `list_ga_actions.py`, these are the ONLY actions available:

1. ✅ `GOOGLE_ANALYTICS_LIST_ACCOUNTS`
2. ✅ `GOOGLE_ANALYTICS_GET_ACCOUNT`
3. ✅ `GOOGLE_ANALYTICS_LIST_AUDIENCES`
4. ✅ `GOOGLE_ANALYTICS_CREATE_EXPANDED_DATA_SET`

### Missing Actions (What You NEED for analytics)

❌ `GA4_GENERATE_CUSTOM_REPORT` - Generate traffic reports
❌ `GA4_GET_REALTIME_DATA` - Get real-time user data
❌ Any report-fetching actions for metrics like pageviews, sessions, users
❌ Any historical data fetching

---

## 📊 What Can You Do With Available Actions?

### 1. GOOGLE_ANALYTICS_LIST_ACCOUNTS
**Purpose**: List all Google Analytics accounts accessible to the user
**Params**: None or minimal
**Returns**: List of GA accounts with metadata

**Example Query:**
```python
result = toolkit.execute_action(
    action="GOOGLE_ANALYTICS_LIST_ACCOUNTS",
    params=json.dumps({})
)
```

**Use Cases:**
- Get list of available GA accounts
- Find account IDs
- Discover which properties are accessible

---

### 2. GOOGLE_ANALYTICS_GET_ACCOUNT
**Purpose**: Get details of a specific GA account
**Params**: `account_id` or `property_id`
**Returns**: Account metadata and configuration

**Example Query:**
```python
result = toolkit.execute_action(
    action="GOOGLE_ANALYTICS_GET_ACCOUNT",
    params=json.dumps({"property_id": "21729668"})
)
```

**Use Cases:**
- Get account configuration
- Verify property access
- Get account metadata

---

### 3. GOOGLE_ANALYTICS_LIST_AUDIENCES
**Purpose**: List audience segments configured in GA4
**Params**: `property_id` (optional)
**Returns**: List of audience segments

**Example Query:**
```python
result = toolkit.execute_action(
    action="GOOGLE_ANALYTICS_LIST_AUDIENCES",
    params=json.dumps({"property_id": "21729668"})
)
```

**Use Cases:**
- Get configured audience segments
- List custom audiences
- Discover audience definitions

---

### 4. GOOGLE_ANALYTICS_CREATE_EXPANDED_DATA_SET
**Purpose**: Create or configure expanded data sets
**Params**: Dataset configuration
**Returns**: Created dataset info

**Example Query:**
```python
result = toolkit.execute_action(
    action="GOOGLE_ANALYTICS_CREATE_EXPANDED_DATA_SET",
    params=json.dumps({
        "property_id": "21729668",
        "dataset_name": "custom_dataset",
        "config": {...}
    })
)
```

**Use Cases:**
- Create custom data configurations
- Set up data exports
- Configure expanded data sets

---

## ❌ What You CANNOT Do (Yet)

### Report-Based Queries NOT Supported:

- ❌ "Show me traffic for last 7 days"
- ❌ "Get active users by country"
- ❌ "Generate pageview report"
- ❌ "Get conversion rate"
- ❌ "Show me top pages"
- ❌ "Get real-time users"
- ❌ "Traffic by device type"
- ❌ "Sessions by source/medium"

**Reason**: ComposeIO's google_analytics integration only has **Admin API** actions, not **Data API** actions.

---

## 🔧 Solutions for Getting Analytics Data

### Option 1: Hybrid Approach (RECOMMENDED)

Use **ComposeIO for connection management** + **Direct GA Data API for reports**

**Architecture:**
```
User Auth → ComposeIO OAuth (google_analytics)
Data Fetching → Direct GA Data API (ga_toolkit.py)
```

**Implementation:**
```python
# Check connection via ComposeIO
status = toolkit.check_integration_status("google_analytics")

# But fetch data via Direct API
from tools.ga_toolkit import GoogleAnalyticsToolkit
ga_toolkit = GoogleAnalyticsToolkit(property_id="21729668")
result = ga_toolkit.run_ga_report(
    metrics="activeUsers,sessions,screenPageViews",
    dimensions="date,source,deviceCategory",
    start_date="7daysAgo",
    end_date="today"
)
```

**Benefits:**
- ✅ Uses ComposeIO's OAuth management
- ✅ Gets actual report data via Direct API
- ✅ Best of both worlds

**Requirement:**
- Must authenticate Direct API with same Google account as ComposeIO
- Run `python authenticate_ga.py` to set up credentials

---

### Option 2: Pure ComposeIO (LIMITED)

Stick with ComposeIO but only use available actions.

**What You Can Query:**
- Account lists
- Account metadata
- Audience configurations
- Data set management

**What You CANNOT Query:**
- Actual traffic data
- Metrics (pageviews, users, sessions)
- Historical reports
- Real-time data

---

### Option 3: Request Feature from ComposeIO

Contact ComposeIO team to add GA Data API actions like:
- `GOOGLE_ANALYTICS_RUN_REPORT`
- `GOOGLE_ANALYTICS_GET_REALTIME_DATA`
- `GOOGLE_ANALYTICS_RUN_PIVOT_REPORT`

---

## 📋 Current Status Summary

| Feature | ComposeIO | Direct API | Hybrid |
|---------|-----------|-----------|---------|
| OAuth Management | ✅ Easy | ⚠️ Manual | ✅ Easy |
| List Accounts | ✅ Yes | ✅ Yes | ✅ Yes |
| Get Account Info | ✅ Yes | ✅ Yes | ✅ Yes |
| Audience Management | ✅ Yes | ✅ Yes | ✅ Yes |
| **Traffic Reports** | ❌ No | ✅ Yes | ✅ Yes |
| **Real-time Data** | ❌ No | ✅ Yes | ✅ Yes |
| **Custom Metrics** | ❌ No | ✅ Yes | ✅ Yes |
| Multi-User Support | ✅ Easy | ⚠️ Complex | ✅ Easy |

---

## ✅ Recommendation

**Use Hybrid Approach:**

1. Keep ComposeIO for:
   - User authentication
   - Connection status checks
   - Account/audience management

2. Use Direct GA API for:
   - All report-based queries
   - Traffic data fetching
   - Time-series sync to database

3. Implementation:
   - ✅ Provider extraction fix applied to `compose_io_toolkit.py`
   - ✅ Direct API integration ready in `tools/ga_toolkit.py`
   - ⚠️ Need to run `python authenticate_ga.py` to set up Direct API credentials

---

## 🎯 Example Queries You Can Do (After Hybrid Setup)

### Using ComposeIO (Admin Actions):

```python
# Query 1: List all my GA accounts
result = toolkit.execute_action("GOOGLE_ANALYTICS_LIST_ACCOUNTS", params="{}")

# Query 2: Get account details for property 21729668
result = toolkit.execute_action("GOOGLE_ANALYTICS_GET_ACCOUNT",
    params='{"property_id": "21729668"}')

# Query 3: List all audience segments
result = toolkit.execute_action("GOOGLE_ANALYTICS_LIST_AUDIENCES",
    params='{"property_id": "21729668"}')
```

### Using Direct API (Data Actions):

```python
from tools.ga_toolkit import GoogleAnalyticsToolkit

ga = GoogleAnalyticsToolkit(property_id="21729668")

# Query 1: Get traffic for last 7 days
result = ga.run_ga_report(
    metrics="activeUsers,sessions,screenPageViews",
    dimensions="date",
    start_date="7daysAgo",
    end_date="today"
)

# Query 2: Get traffic by country and device
result = ga.run_ga_report(
    metrics="activeUsers,sessions",
    dimensions="country,deviceCategory",
    start_date="30daysAgo",
    end_date="today"
)

# Query 3: Get real-time active users
result = ga.get_realtime_users()
```

---

**Status**: ✅ ComposeIO connected, ⚠️ Direct API needs authentication
**Next Step**: Run `python authenticate_ga.py` to enable report queries
**Last Updated**: 2026-02-11
