# Google Analytics Time-Series Sync Implementation Plan

**Date:** 2026-02-11
**Based On:** Gmail time-series sync (Phases 1-5 complete)
**Status:** Planning Phase

---

## 🎯 Goal

Implement the same time-series synchronization pattern for Google Analytics that we successfully built for Gmail:
1. Fetch GA data via ComposeIO MCP
2. Load into per-user Doltgres tables
3. Incremental sync (only new data)
4. Background workers (historical + scheduled updates)
5. Fast SQL queries on loaded data

---

## 📊 Gmail vs Google Analytics: Key Differences

| Aspect | Gmail | Google Analytics |
|--------|-------|------------------|
| **MCP Action** | `GMAIL_FETCH_EMAILS` | `GA4_GENERATE_CUSTOM_REPORT` |
| **Primary Key** | `email_id` (unique, immutable) | `date` + `dimensions` (composite) |
| **Time Field** | `date` (email timestamp) | `date` (report date) |
| **Data Mutability** | Immutable (emails don't change) | **Mutable** (GA data updates for ~48hrs) |
| **Volume** | ~100-500 emails/month | ~30-90 rows/month (daily data) |
| **Pagination** | Page tokens | Date ranges |
| **UPSERT Logic** | ON CONFLICT (email_id) | **ON CONFLICT (date, dimension_key)** |

---

## 🏗️ Architecture (Same 5-Step Pattern)

```
User: "Show me my Google Analytics traffic for last month"
    ↓
┌─────────────────────────────────────────────────────────────┐
│ Step 1: Intent Detection                                   │
│  - Detect: MCP_QUERY with provider=google_analytics        │
│  - Extract: Time range, metrics, dimensions                │
└─────────────────────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────────────────────┐
│ Step 2: Data Fetching via ComposeIO                        │
│  - Provider: google_analytics_4                            │
│  - Action: GA4_GENERATE_CUSTOM_REPORT                      │
│  - Time Window: Calculate (e.g., last 90 days)            │
│  - Pagination: Loop through date ranges if needed          │
│  - Returns: Rows with dimensions + metrics                 │
└─────────────────────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────────────────────┐
│ Step 3: Schema Inference                                   │
│  - Detect columns: date, dimensions, metrics               │
│  - Generate table name: ga_reports_{session_id}            │
│  - Create schema with proper types                         │
│  - Add indexes on date and key dimensions                  │
└─────────────────────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────────────────────┐
│ Step 4: Data Loading (UPSERT!)                             │
│  - Load into Doltgres table                                │
│  - UPSERT on (date, dimension_key) - GA data can update!  │
│  - Track last_synced_at for each row                       │
│  - Create Dolt commit                                      │
└─────────────────────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────────────────────┐
│ Step 5: Incremental Sync Setup                             │
│  - Full Sync: Last 90 days on first request               │
│  - Incremental: Only dates since last sync                 │
│  - Resync Window: Re-fetch last 3 days (GA data updates!) │
│  - Background: Historical + scheduled updates              │
└─────────────────────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────────────────────┐
│ Step 6: SQL Query Execution                                │
│  - Query loaded GA data from Doltgres                      │
│  - Fast aggregations, trends, comparisons                  │
│  - No live API calls!                                      │
└─────────────────────────────────────────────────────────────┘
```

---

## 🔑 Critical Differences from Gmail

### 1. **Composite Primary Key** (NOT single ID)

**Gmail:**
```sql
PRIMARY KEY (email_id)  -- Simple, single column
```

**Google Analytics:**
```sql
PRIMARY KEY (date, dimension_key)  -- Composite key
-- OR
PRIMARY KEY (date, source, medium, device_category)  -- Multi-column
```

**Why:** GA reports have multiple rows per date (one per dimension combination)

---

### 2. **Data Mutability** (GA data changes!)

**Gmail:**
- Emails are immutable once sent/received
- UPSERT only prevents duplicates

**Google Analytics:**
- GA data updates for ~48 hours after collection
- Session attribution can change
- Conversions can be delayed

**Solution:** Always re-fetch last 3 days to capture updates

```python
# Incremental sync for GA
if sync_strategy == "INCREMENTAL_SYNC":
    # Fetch new data PLUS last 3 days overlap
    fetch_since = last_synced_at - timedelta(days=3)
```

---

### 3. **Time Window Calculation**

**Gmail:**
```python
# 3 months default, query-based like "after:2025/11/14"
gmail_query = f"after:{start_date.strftime('%Y/%m/%d')}"
```

**Google Analytics:**
```python
# Date ranges, API-specific format
params = {
    "start_date": "90daysAgo",  # or "2026-01-01"
    "end_date": "today",
    "metrics": "activeUsers,sessions,pageViews",
    "dimensions": "date,source,medium"
}
```

**Date Formats:**
- Relative: `7daysAgo`, `30daysAgo`, `90daysAgo`, `today`, `yesterday`
- Absolute: `2026-01-01`, `2026-02-11`

---

### 4. **Schema Structure**

**Gmail Table:**
```sql
CREATE TABLE gmail_emails_abc123 (
    email_id VARCHAR(255) PRIMARY KEY,
    from_email TEXT,
    subject TEXT,
    date TIMESTAMP,
    is_unread BOOLEAN,
    last_synced_at TIMESTAMP,
    created_at TIMESTAMP
);
```

**Google Analytics Table:**
```sql
CREATE TABLE ga_reports_abc123 (
    date DATE NOT NULL,

    -- Dimensions (can be NULL if not requested)
    source VARCHAR(255),
    medium VARCHAR(255),
    campaign VARCHAR(255),
    device_category VARCHAR(50),
    country VARCHAR(100),

    -- Metrics (always present)
    sessions INTEGER,
    users INTEGER,
    new_users INTEGER,
    page_views INTEGER,
    bounce_rate DECIMAL(5,2),
    avg_session_duration DECIMAL(10,2),

    -- Metadata
    last_synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Composite primary key
    PRIMARY KEY (date, source, medium, device_category)
);

-- Indexes
CREATE INDEX idx_ga_date ON ga_reports_abc123(date);
CREATE INDEX idx_ga_source ON ga_reports_abc123(source);
CREATE INDEX idx_ga_device ON ga_reports_abc123(device_category);
```

**Key Points:**
- Dimensions can be NULL (depends on user's query)
- Metrics are always present
- Composite primary key includes date + selected dimensions
- Flexible schema based on requested dimensions

---

## 📝 File Structure (Reusing Gmail Pattern)

```
agents/new_sql/
├── mcp_data_fetcher.py          # ✅ EXISTS (Gmail)
│   ├── fetch_gmail_messages_via_mcp()
│   └── fetch_ga_reports_via_mcp()        # ← ADD THIS

├── schema_inferrer.py           # ✅ EXISTS (Gmail)
│   ├── infer_gmail_schema()
│   └── infer_ga_schema()                 # ← ADD THIS

├── mcp_data_loader.py           # ✅ EXISTS (Gmail)
│   ├── load_gmail_data()
│   └── load_ga_data()                    # ← ADD THIS

├── mcp_sync_manager.py          # ✅ EXISTS (Gmail)
│   ├── determine_gmail_sync_strategy()
│   └── determine_ga_sync_strategy()      # ← ADD THIS

├── orchestrator.py              # ✅ EXISTS (Gmail)
│   ├── handle_mcp_query() - Gmail logic
│   └── Update to support GA provider     # ← MODIFY THIS

└── sync_job_manager.py          # ✅ EXISTS (Gmail)
    ├── start_gmail_background_sync()
    └── start_ga_background_sync()        # ← ADD THIS
```

---

## 🛠️ Implementation Steps

### Phase 1: GA Data Fetcher (Week 1)

**Task:** Adapt Gmail fetcher for Google Analytics

**New Function:** `fetch_ga_reports_via_mcp()`

```python
# agents/new_sql/mcp_data_fetcher.py

async def fetch_ga_reports_via_mcp(
    access_token: str,
    user_id: str,
    time_window: Optional[Dict] = None,
    metrics: List[str] = None,
    dimensions: List[str] = None,
    max_rows: int = 10000
) -> Dict[str, Any]:
    """
    Fetch Google Analytics reports via ComposeIO MCP server.

    Similar to fetch_gmail_messages_via_mcp() but for GA data.

    Args:
        access_token: User's OpenAnalyst access token
        user_id: User ID for logging
        time_window: Time window dict from calculate_ga_time_window()
        metrics: List of GA metrics (e.g., ["sessions", "users"])
        dimensions: List of GA dimensions (e.g., ["date", "source"])
        max_rows: Maximum rows to fetch

    Returns:
        Dict with fetched data:
        {
            "status": "success" | "error",
            "rows": List[Dict],  # GA report rows
            "count": int,
            "time_window": Dict,
            "truncated": bool,
            "message": str
        }
    """

    logger.info(f"[GA Fetcher] Starting fetch for user {user_id}")

    # Default to last 90 days if no time window
    if time_window is None:
        time_window = calculate_ga_time_window(days=90)

    # Default metrics and dimensions
    if metrics is None:
        metrics = ["sessions", "users", "pageViews"]
    if dimensions is None:
        dimensions = ["date", "source", "medium"]

    try:
        from tools.compose_io_toolkit import ComposeIOToolkit

        compose_toolkit = ComposeIOToolkit(access_token=access_token)

        logger.info(f"[GA Fetcher] Time: {time_window['start_date']} to {time_window['end_date']}")
        logger.info(f"[GA Fetcher] Metrics: {metrics}")
        logger.info(f"[GA Fetcher] Dimensions: {dimensions}")

        # Build GA API params
        params = {
            "start_date": time_window["start_date"],
            "end_date": time_window["end_date"],
            "metrics": ",".join(metrics),
            "dimensions": ",".join(dimensions),
            "limit": max_rows
        }

        # Execute GA fetch action
        result_str = compose_toolkit.execute_action(
            action="GA4_GENERATE_CUSTOM_REPORT",
            params=json.dumps(params)
        )

        # Parse result
        try:
            logger.info(f"[GA Fetcher] Raw response (first 500 chars): {str(result_str)[:500]}")
            result = json.loads(result_str)
        except json.JSONDecodeError as e:
            logger.error(f"[GA Fetcher] Failed to parse response: {e}")
            logger.error(f"[GA Fetcher] Response: {result_str}")
            return {
                "status": "error",
                "rows": [],
                "count": 0,
                "message": f"Failed to parse GA response: {e}"
            }

        # Extract rows from response
        # GA response structure: {"data": {"rows": [...]}} or {"rows": [...]}
        if isinstance(result, dict) and "data" in result:
            rows = result["data"].get("rows", [])
        elif isinstance(result, dict) and "rows" in result:
            rows = result["rows"]
        else:
            logger.warning("[GA Fetcher] Unexpected response structure")
            rows = []

        if not rows:
            logger.warning("[GA Fetcher] No rows returned from GA")
            return {
                "status": "success",
                "rows": [],
                "count": 0,
                "time_window": time_window,
                "truncated": False,
                "message": "No data available for the requested period"
            }

        logger.info(f"[GA Fetcher] Fetched {len(rows)} rows")

        return {
            "status": "success",
            "rows": rows,
            "count": len(rows),
            "time_window": time_window,
            "truncated": len(rows) >= max_rows,
            "message": f"Successfully fetched {len(rows)} rows"
        }

    except Exception as e:
        logger.error(f"[GA Fetcher] Error: {e}")
        import traceback
        traceback.print_exc()

        return {
            "status": "error",
            "rows": [],
            "count": 0,
            "message": f"GA fetch failed: {str(e)}"
        }


def calculate_ga_time_window(days: int = 90) -> Dict[str, Any]:
    """
    Calculate Google Analytics time window.

    Args:
        days: Number of days to fetch (default: 90)

    Returns:
        Dict with time window info:
        {
            "start_date": "2025-11-14",  # Absolute date
            "end_date": "2026-02-11",    # Absolute date
            "start_date_relative": "90daysAgo",  # For GA API
            "end_date_relative": "today",        # For GA API
            "days": 90
        }
    """

    from datetime import datetime, timedelta, timezone

    end_date = datetime.now(timezone.utc)
    start_date = end_date - timedelta(days=days)

    return {
        "start_date": start_date.strftime("%Y-%m-%d"),
        "end_date": end_date.strftime("%Y-%m-%d"),
        "start_date_relative": f"{days}daysAgo",
        "end_date_relative": "today",
        "days": days
    }
```

**Testing:**
```python
# Test the GA fetcher
import asyncio
from agents.new_sql.mcp_data_fetcher import fetch_ga_reports_via_mcp

result = asyncio.run(fetch_ga_reports_via_mcp(
    access_token="YOUR_TOKEN",
    user_id="test-user",
    time_window=None,  # Defaults to last 90 days
    metrics=["sessions", "users", "pageViews"],
    dimensions=["date", "source", "medium"]
))

print(f"Fetched {result['count']} rows")
print(f"Time window: {result['time_window']}")
```

---

### Phase 2: GA Schema Inference (Week 1)

**Task:** Detect GA column types and generate schema

**New Function:** `infer_ga_schema()`

```python
# agents/new_sql/schema_inferrer.py

def infer_ga_schema(
    rows: List[Dict[str, Any]],
    session_id: str,
    metrics: List[str],
    dimensions: List[str]
) -> Dict[str, Any]:
    """
    Infer Google Analytics schema from report rows.

    Args:
        rows: GA report rows
        session_id: User session ID
        metrics: List of metrics requested
        dimensions: List of dimensions requested

    Returns:
        Schema metadata dict
    """

    if not rows:
        raise ValueError("Cannot infer schema from empty rows")

    # Generate table name
    table_name = generate_table_name("ga_reports", session_id)

    # Define schema
    columns = []

    # Always include date
    columns.append({
        "name": "date",
        "type": "DATE",
        "nullable": False,
        "indexed": True
    })

    # Add dimension columns
    for dim in dimensions:
        if dim == "date":
            continue  # Already added

        # Map GA dimension names to SQL types
        dim_type = map_ga_dimension_to_sql_type(dim)
        columns.append({
            "name": dim,
            "type": dim_type,
            "nullable": True,  # Dimensions can be NULL
            "indexed": dim in ["source", "medium", "device_category", "country"]
        })

    # Add metric columns
    for metric in metrics:
        metric_type = map_ga_metric_to_sql_type(metric)
        columns.append({
            "name": metric,
            "type": metric_type,
            "nullable": False,
            "indexed": False
        })

    # Add metadata columns
    columns.extend([
        {"name": "last_synced_at", "type": "TIMESTAMP", "nullable": False, "indexed": False},
        {"name": "created_at", "type": "TIMESTAMP", "nullable": False, "indexed": False}
    ])

    # Define primary key (composite)
    primary_key_cols = ["date"] + [d for d in dimensions if d != "date"]

    return {
        "table_name": table_name,
        "schema_name": "public",
        "columns": columns,
        "primary_key": primary_key_cols,
        "indexes": ["date"] + [d for d in dimensions if d in ["source", "medium", "device_category"]],
        "provider": "google_analytics"
    }


def map_ga_dimension_to_sql_type(dimension: str) -> str:
    """Map GA dimension name to SQL type."""

    dimension_types = {
        "source": "VARCHAR(255)",
        "medium": "VARCHAR(255)",
        "campaign": "VARCHAR(255)",
        "device_category": "VARCHAR(50)",
        "country": "VARCHAR(100)",
        "city": "VARCHAR(100)",
        "browser": "VARCHAR(100)",
        "page_path": "TEXT",
        "event_name": "VARCHAR(255)"
    }

    return dimension_types.get(dimension, "VARCHAR(255)")


def map_ga_metric_to_sql_type(metric: str) -> str:
    """Map GA metric name to SQL type."""

    metric_types = {
        "sessions": "INTEGER",
        "users": "INTEGER",
        "new_users": "INTEGER",
        "page_views": "INTEGER",
        "screen_page_views": "INTEGER",
        "active_users": "INTEGER",
        "bounce_rate": "DECIMAL(5,2)",
        "engagement_rate": "DECIMAL(5,2)",
        "avg_session_duration": "DECIMAL(10,2)",
        "conversions": "INTEGER",
        "total_revenue": "DECIMAL(15,2)"
    }

    return metric_types.get(metric, "DECIMAL(15,2)")
```

---

### Phase 3: GA Data Loader (Week 2)

**Task:** Load GA data with UPSERT on composite key

**Key Difference:** Composite primary key!

```python
# agents/new_sql/mcp_data_loader.py

def build_ga_upsert_statement(
    table_name: str,
    row: Dict[str, Any],
    columns: List[str],
    primary_key_cols: List[str]
) -> str:
    """
    Build UPSERT statement for Google Analytics (composite key).

    Unlike Gmail (single email_id), GA uses composite key (date + dimensions).
    """

    # Build INSERT
    insert_sql = build_insert_statement(table_name, row, columns)

    # Build UPDATE clause (exclude primary key columns and created_at)
    update_cols = [col for col in columns if col not in primary_key_cols and col != "created_at"]
    update_clause = ", ".join([f"{col} = EXCLUDED.{col}" for col in update_cols])

    # Build UPSERT with composite key
    upsert_sql = f"""
    {insert_sql}
    ON CONFLICT ({', '.join(primary_key_cols)})
    DO UPDATE SET {update_clause}
    """

    return upsert_sql
```

---

### Phase 4: Incremental Sync Strategy (Week 2)

**Key Difference:** Re-fetch last 3 days (GA data updates!)

```python
# agents/new_sql/mcp_sync_manager.py

def determine_ga_sync_strategy(
    table_name: str,
    schema_name: str = "public"
) -> Dict[str, Any]:
    """
    Determine GA sync strategy (similar to Gmail but with resync window).

    Key difference: GA data updates for ~48hrs, so always re-fetch last 3 days.
    """

    # Check if table exists
    table_exists = check_table_exists(table_name, schema_name)

    if not table_exists:
        return {
            "strategy": "FULL_SYNC",
            "reason": "Table does not exist",
            "fetch_since": None
        }

    # Get row count and last sync
    row_count = get_table_row_count(table_name, schema_name)
    last_synced_at = get_last_synced_at(table_name, schema_name)

    if row_count == 0:
        return {
            "strategy": "FULL_SYNC",
            "reason": "Table is empty",
            "fetch_since": None
        }

    if last_synced_at is None:
        return {
            "strategy": "FULL_SYNC",
            "reason": "No sync timestamp found",
            "fetch_since": None
        }

    # INCREMENTAL SYNC with 3-day resync window
    # This is THE KEY DIFFERENCE for GA!
    resync_window_days = 3
    fetch_since = last_synced_at - timedelta(days=resync_window_days)

    return {
        "strategy": "INCREMENTAL_SYNC",
        "reason": f"Fetching since {fetch_since} (including {resync_window_days}-day resync window)",
        "fetch_since": fetch_since,
        "resync_window_days": resync_window_days
    }
```

---

## 🎯 Success Criteria

- [ ] GA data fetches successfully via ComposeIO
- [ ] Schema inferred correctly with composite keys
- [ ] Data loads into Doltgres with UPSERT
- [ ] Incremental sync works with 3-day resync window
- [ ] Background sync workers handle GA data
- [ ] SQL queries execute fast on loaded data

---

## 📊 Example User Flow

**Request 1: First Sync**
```
User: "Show me my Google Analytics traffic for last month"

Response:
- Provider: Google Analytics (via MCP)
- Date Range: 2026-01-12 to 2026-02-11 (30 days)
- Rows Fetched: 90 (30 days × 3 source/medium combos)
- Rows Loaded: 90
- Sync Type: FULL_SYNC
- Table: ga_reports_abc123

Query Result:
- Total Sessions: 12,450
- Total Users: 8,200
- Top Source: organic (6,500 sessions)
```

**Request 2: Incremental Sync**
```
User: "Update my GA data and show me today's traffic"

Response:
- Sync Type: INCREMENTAL_SYNC
- Fetched: Last 3 days (Feb 9-11) - resync window!
- Rows Updated: 9 (3 rows/day × 3 days)
- New Rows: 3 (today's data)

Query Result:
- Today's Sessions: 450
- Today's Users: 320
```

---

## 📖 Next Steps

1. **Review this plan** - Does it match your Google Analytics needs?
2. **Share GA document** - You mentioned you have a document about GA integration
3. **Start implementation** - Begin with Phase 1 (GA Data Fetcher)
4. **Test with real data** - Verify GA API responses match expectations

---

**Status:** Planning Complete - Ready for Development
**Estimated Time:** 2 weeks (parallel to Gmail maintenance)
**Complexity:** Medium (reusing 80% of Gmail code)
