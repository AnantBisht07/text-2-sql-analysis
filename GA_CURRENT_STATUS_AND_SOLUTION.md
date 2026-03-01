# Google Analytics Integration - Current Status & Solution

**Date**: 2026-02-11
**Property ID**: 21729668 (10x.in website)

---

## 📋 Current Situation (After Investigation)

### What We Found:

1. **ComposeIO has ONLY ONE GA integration:**
   - Provider: `google_analytics` (Admin API only) - ✅ CONNECTED
   - Available actions: 4 admin actions (LIST_ACCOUNTS, GET_ACCOUNT, LIST_AUDIENCES, CREATE_EXPANDED_DATA_SET)
   - NO Data API report actions (GA4_RUN_REPORT, GA_RUN_REPORT, etc.)

2. **ComposeIO does NOT have separate ga/ga4 providers:**
   - Tested: "ga", "ga4", "google_analytics_data" all return "Unsupported integration"
   - The GA_COMPOSEIO_SOLUTION.md document was incorrect about TWO separate integrations

3. **Current code (ga_data_fetcher.py) uses Direct GA API:**
   - Uses GoogleAnalyticsToolkit from tools/ga_toolkit.py
   - Requires separate OAuth authentication (credentials.json + ga_token.json)
   - User does NOT want this - wants single ComposeIO authentication

### The Problem:
- User wants to use ComposeIO OAuth (deepak.c@openanalyst.com) for GA
- Current code requires separate GA OAuth (ga_token.json)
- This confuses users with multiple authentication flows

---

## ✅ Correct Solution

### Hybrid Approach: ComposeIO OAuth + Direct GA Data API HTTP Calls

1. **Get OAuth access token from ComposeIO:**
   - ComposeIO's google_analytics connection has OAuth token
   - Extract token via ComposeIO API

2. **Make direct HTTP calls to GA Data API v1beta:**
   - Endpoint: `POST https://analyticsdata.googleapis.com/v1beta/properties/21729668:runReport`
   - Use ComposeIO's OAuth token in Authorization header
   - Parse GA4 response (dimensions + metrics)

3. **Load data into Doltgres:**
   - Use existing ga_data_loader.py (already built)
   - Use existing ga_schema_agent.py (already built)
   - Use existing orchestrator integration (already built)

---

## 🔧 Implementation Changes Needed

### File: `agents/new_sql/ga_data_fetcher.py`

**Current approach (WRONG):**
```python
from tools.ga_toolkit import GoogleAnalyticsToolkit  # Requires ga_token.json
ga_toolkit = GoogleAnalyticsToolkit(property_id=property_id)
result_str = ga_toolkit.run_ga_report(...)  # Separate OAuth
```

**New approach (CORRECT):**
```python
import requests
from tools.compose_io_toolkit import ComposeIOToolkit

# Step 1: Get OAuth token from ComposeIO
compose_toolkit = ComposeIOToolkit(access_token=user_access_token)
google_token = compose_toolkit.get_google_oauth_token()  # NEW METHOD

# Step 2: Call GA Data API directly with ComposeIO's OAuth token
headers = {
    "Authorization": f"Bearer {google_token}",
    "Content-Type": "application/json"
}

payload = {
    "dateRanges": [{"startDate": start_date, "endDate": end_date}],
    "dimensions": [{"name": d} for d in dimensions_list],
    "metrics": [{"name": m} for m in metrics_list],
    "limit": max_rows
}

response = requests.post(
    f"https://analyticsdata.googleapis.com/v1beta/properties/{property_id}:runReport",
    headers=headers,
    json=payload,
    timeout=30
)

# Step 3: Parse response (same format as before)
data = response.json()
rows = parse_ga_response(data)  # Flatten to dict format
```

### File: `tools/compose_io_toolkit.py`

**Add new method:**
```python
def get_google_oauth_token(self) -> str:
    """
    Get Google OAuth access token from ComposeIO's google_analytics connection.

    Returns:
        Google OAuth access token string

    Raises:
        Exception: If google_analytics not connected or token retrieval fails
    """
    # Try to get token from ComposeIO connection
    # This may require calling ComposeIO API endpoint to get OAuth token
    # Endpoint TBD - may need to check ComposeIO docs or API
    pass
```

---

## 📝 Code Size Estimate

**Minimal changes needed (~50 lines total):**

1. **compose_io_toolkit.py**: Add `get_google_oauth_token()` method (~30 lines)
2. **ga_data_fetcher.py**: Replace GoogleAnalyticsToolkit with HTTP calls (~20 lines)

**Already built (no changes needed):**
- ✅ ga_data_loader.py (~350 lines) - Loads GA data into Doltgres
- ✅ ga_schema_agent.py (~360 lines) - Infers schema from GA data
- ✅ orchestrator.py GA integration (~340 lines) - Full pipeline with sync strategy

**Total new code**: ~50 lines
**Total existing code**: ~1050 lines (already working)

---

## 🎯 Next Steps

1. **Add get_google_oauth_token() to ComposeIOToolkit**
   - Check if ComposeIO has an endpoint to get OAuth tokens
   - Implement method to extract Google OAuth token
   - Handle errors if google_analytics not connected

2. **Update ga_data_fetcher.py to use ComposeIO OAuth**
   - Replace GoogleAnalyticsToolkit with direct HTTP calls
   - Use ComposeIO OAuth token for authentication
   - Keep same response format (flattened rows)

3. **Test complete flow:**
   - "Load GA data for last 30 days"
   - Should fetch via ComposeIO OAuth → Load to Doltgres → Return success

4. **Fallback if OAuth token not available:**
   - Keep existing GoogleAnalyticsToolkit as fallback
   - Show user clear error: "Please connect Google Analytics via ComposeIO first"

---

## ✅ Success Criteria

- [x] All GA code already exists (loader, schema, orchestrator)
- [ ] Add get_google_oauth_token() method to ComposeIOToolkit
- [ ] Update ga_data_fetcher.py to use ComposeIO OAuth
- [ ] Test: "Load GA data for property 21729668"
- [ ] Verify: Single authentication flow (ComposeIO only)
- [ ] Verify: Data loads into Doltgres successfully

**Status**: Ready to implement OAuth token extraction (~50 lines of code)
**Estimated time**: 30 minutes
