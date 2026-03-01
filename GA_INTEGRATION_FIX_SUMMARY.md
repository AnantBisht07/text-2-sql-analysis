# Google Analytics Integration - Issue & Solution

**Date**: 2026-02-11
**Property ID**: 21729668
**Website**: 10x.in

---

## 🔍 Problem Discovered

### Issue 1: ComposeIO Missing Report Actions

ComposeIO's `google_analytics` provider **does not have report-fetching actions**!

**Available actions:**
- ✅ `GOOGLE_ANALYTICS_LIST_ACCOUNTS`
- ✅ `GOOGLE_ANALYTICS_GET_ACCOUNT`
- ✅ `GOOGLE_ANALYTICS_LIST_AUDIENCES`
- ✅ `GOOGLE_ANALYTICS_CREATE_EXPANDED_DATA_SET`

**Missing actions:**
- ❌ `GA4_GENERATE_CUSTOM_REPORT` (used in code, doesn't exist)
- ❌ `GA4_GET_REALTIME_DATA`
- ❌ Any report-fetching actions

**Evidence:**
```bash
python list_ga_actions.py
# Returns only 4 account management actions, NO report actions
```

### Issue 2: Wrong Authentication Approach

The code was trying to use ComposeIO actions that don't exist:
```python
# agents/new_sql/ga_data_fetcher.py (OLD CODE)
result_str = compose_toolkit.execute_action(
    action="GA4_GENERATE_CUSTOM_REPORT",  # ❌ This action doesn't exist!
    params=json.dumps(params)
)
```

---

## ✅ Solution Implemented

### Switched to Direct Google Analytics Data API

**File Modified**: `agents/new_sql/ga_data_fetcher.py`

**Changes:**
1. Removed ComposeIO integration
2. Added Direct GA API integration via `GoogleAnalyticsToolkit`
3. Uses `run_ga_report()` method from `tools/ga_toolkit.py`

**New Code:**
```python
# Import Direct GA toolkit
from tools.ga_toolkit import GoogleAnalyticsToolkit

# Create toolkit with property ID
ga_toolkit = GoogleAnalyticsToolkit(property_id="21729668")

# Fetch report directly
result_str = ga_toolkit.run_ga_report(
    metrics=metrics,
    dimensions=dimensions,
    start_date=time_window["start_date"],
    end_date=time_window["end_date"]
)
```

---

## 🔑 Authentication Required

### Current Issue

The existing `ga_token.json` OAuth credentials **don't have access** to property 21729668.

**Error:**
```
403 User does not have sufficient permissions for this property
```

### Solution: Re-authenticate with Correct Account

Run the authentication script:

```bash
python authenticate_ga.py
```

**Important:**
- Log in with the **same Google account** used in ComposeIO
- Based on ComposeIO connection status, this is likely: **deepak.c@openanalyst.com**
- Grant all required permissions
- This will update `ga_token.json` with correct credentials

---

## 📋 Files Modified

### 1. `agents/new_sql/ga_data_fetcher.py`
**Changes:**
- Removed ComposeIO integration
- Added Direct GA API integration
- Updated docstrings
- Simplified error handling for Direct API response format

### 2. Created Test Scripts:
- ✅ `test_ga_direct_api.py` - Test GA Direct API integration
- ✅ `authenticate_ga.py` - Re-authenticate with correct Google account

---

## 🧪 Testing Steps

### Step 1: Authenticate
```bash
python authenticate_ga.py
```
- Browser window will open
- Log in with account that has access to property 21729668
- Grant permissions
- Script will test connection automatically

### Step 2: Test Integration
```bash
python test_ga_direct_api.py
```
- Should fetch 7 days of GA data
- Verify metrics: activeUsers, sessions, screenPageViews
- Verify dimensions: date, source, deviceCategory

### Step 3: Run Full Orchestrator
Once authentication works, test the full flow:
```bash
docker-compose up -d
# Run orchestrator with GA query
```

---

## 📊 Architecture Decision

**Why Direct API instead of ComposeIO?**

| Feature | ComposeIO | Direct API |
|---------|-----------|------------|
| Report Fetching | ❌ Not available | ✅ Full support |
| Real-time Data | ❌ Not available | ✅ Available |
| Custom Reports | ❌ Not available | ✅ Available |
| OAuth Management | ✅ Centralized | ⚠️ Manual (ga_token.json) |
| Multi-user Support | ✅ Easy | ⚠️ One user per token |

**Decision**: Use **Direct API** because ComposeIO doesn't support report fetching.

**Future Consideration**:
- If ComposeIO adds report actions, can migrate back
- Or hybrid approach: Use ComposeIO for user auth, Direct API for fetching

---

## 🔄 Migration from ComposeIO to Direct API

### What Changed

**Before (ComposeIO approach):**
```python
compose_toolkit = ComposeIOToolkit(access_token=access_token)
result = compose_toolkit.execute_action(
    action="GA4_GENERATE_CUSTOM_REPORT",
    params=json.dumps(params)
)
```

**After (Direct API approach):**
```python
ga_toolkit = GoogleAnalyticsToolkit(property_id="21729668")
result = ga_toolkit.run_ga_report(
    metrics=metrics,
    dimensions=dimensions,
    start_date=start_date,
    end_date=end_date
)
```

### Response Format

**Direct API Response:**
```json
{
  "status": "success",
  "property_id": "21729668",
  "date_range": "7daysAgo to today",
  "row_count": 100,
  "data": [
    {
      "date": "20240204",
      "source": "google",
      "deviceCategory": "mobile",
      "activeUsers": "1234",
      "sessions": "5678"
    }
  ]
}
```

---

## ✅ Next Steps

1. **[ACTION REQUIRED]** Run `python authenticate_ga.py` to authenticate with correct account
2. Test with `python test_ga_direct_api.py`
3. Once working, test full orchestrator with GA queries
4. Verify data loads into Doltgres database
5. Apply incremental sync pattern (90-day full, 3-day resync)

---

## 📝 Notes

- **Property ID**: Defaults to 21729668 (10x.in) if not provided
- **OAuth Credentials**: Stored in `ga_token.json`
- **Client Credentials**: Stored in `credentials.json`
- **Token Refresh**: Automatic via `ga_toolkit._load_or_refresh_credentials()`
- **Docker Support**: Can load credentials from `GA_TOKEN_JSON` env var

---

**Status**: ✅ Code updated, waiting for authentication with correct Google account
**Last Updated**: 2026-02-11
