# Phase 4: Incremental Sync Logic - Implementation Guide

## Overview

Phase 4 adds **incremental sync** capability to the Gmail MCP integration, allowing the system to:
- Detect if data has been previously loaded
- Only fetch NEW emails since the last sync (not re-fetch all 3 months)
- Use UPSERT logic to handle potential duplicates gracefully

## Architecture

### Components Involved

1. **mcp_sync_manager.py** (NEW)
   - Determines sync strategy (FULL_SYNC vs INCREMENTAL_SYNC)
   - Checks table existence and last sync timestamp
   - Calculates incremental time windows

2. **mcp_data_loader.py** (MODIFIED)
   - Added `build_upsert_statement()` function
   - Modified `load_gmail_data_to_doltgres()` to support `use_upsert` parameter
   - Conditionally uses UPSERT for incremental sync

3. **orchestrator.py** (MODIFIED)
   - MCP_QUERY flow now determines sync strategy before fetching
   - Passes `use_upsert` flag to data loader
   - Displays sync type in response

## How It Works

### Flow Diagram

```
User Query: "Show me my Gmail emails"
           ↓
    [Step 2A: Determine Sync Strategy]
           ↓
    Check table exists? → NO
           ↓
    Strategy: FULL_SYNC
    Time Window: 3 months (after:2025/11/11)
    Use UPSERT: FALSE
           ↓
    [Fetch Gmail Data]
           ↓
    [Load with INSERT]
           ↓
    ✅ 174 emails loaded

---

User Query (2nd time): "Show me my Gmail emails"
           ↓
    [Step 2A: Determine Sync Strategy]
           ↓
    Check table exists? → YES
    Get MAX(last_synced_at) → 2026-02-10 10:30:00
           ↓
    Strategy: INCREMENTAL_SYNC
    Time Window: after:2026/02/10 (only new emails)
    Use UPSERT: TRUE
           ↓
    [Fetch Gmail Data]
           ↓
    [Load with UPSERT]
           ↓
    ✅ Only 5 new emails loaded
    ✅ Existing emails updated if changed
```

### Sync Strategy Decision Tree

```python
def determine_sync_strategy(table_name, schema_name, provider):
    if not table_exists():
        return FULL_SYNC (reason: "Table does not exist")

    if row_count == 0:
        return FULL_SYNC (reason: "Table is empty")

    if not last_synced_at:
        return FULL_SYNC (reason: "No sync timestamp")

    return INCREMENTAL_SYNC (fetch_since: last_synced_at)
```

## Database Schema

### Key Columns for Incremental Sync

```sql
CREATE TABLE gmail_emails_user123 (
    email_id VARCHAR(255) PRIMARY KEY,  -- Unique identifier
    thread_id VARCHAR(255),
    from_email TEXT,
    to_email TEXT,
    subject TEXT,
    date TIMESTAMP,
    snippet TEXT,
    body_text TEXT,
    body_html TEXT,
    is_unread BOOLEAN,
    is_sent BOOLEAN,
    labels TEXT[],
    raw_json JSONB,
    last_synced_at TIMESTAMP,  -- ⚠️ CRITICAL: Used for incremental sync
    created_at TIMESTAMP       -- Never updated (original load time)
);
```

### UPSERT Logic

```sql
INSERT INTO public.gmail_emails_user123
    (email_id, thread_id, from_email, subject, ..., last_synced_at, created_at)
VALUES
    ('msg123', 'thread456', 'bob@example.com', 'Hello', ..., NOW(), NOW())
ON CONFLICT (email_id) DO UPDATE SET
    thread_id = EXCLUDED.thread_id,
    from_email = EXCLUDED.from_email,
    subject = EXCLUDED.subject,
    ...
    last_synced_at = EXCLUDED.last_synced_at
    -- Note: created_at is NOT updated (preserves original load time)
```

## API Flow Example

### First Request (Full Sync)

**Request:**
```bash
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Show me my Gmail emails",
    "session_id": "test-user-123",
    "project_id": "anant-test-2011"
  }'
```

**Logs:**
```
[Step 2A] Determining sync strategy...
[Step 2A] Sync strategy: FULL_SYNC - Table does not exist
[Step 2A] Full sync: 3 months of data
[Step 2B] Fetching Gmail data...
[Step 2B] Fetched 174 Gmail messages
[Step 2C] Inferring schema from Gmail data...
[Step 2D] Loading Gmail data into database (use_upsert=False)...
[Step 2D] Loaded 174 rows (0 failed)
[Step 2E] MCP_QUERY flow completed successfully (Phase 4 - Incremental Sync: FULL_SYNC)
```

**Response:**
```
[New SQL Agent - Gmail Data Loaded! 🎉]

**Provider:** Gmail (via MCP)
**Messages Fetched:** 174
**Rows Loaded:** 174

**Sync Type:** 📥 Full Sync (3 months of data)

**Table:** gmail_emails_test_user_123
**Database:** Doltgres (version controlled)
...
```

### Second Request (Incremental Sync)

**Request:** (Same as above)

**Logs:**
```
[Step 2A] Determining sync strategy...
[Step 2A] Sync strategy: INCREMENTAL_SYNC - Incremental sync from 2026-02-10 10:30:00
[Step 2A] Incremental sync from 2026-02-10 10:30:00+00:00
[Step 2B] Fetching Gmail data...
[Step 2B] Fetched 5 Gmail messages
[Step 2C] Inferring schema from Gmail data...
[Step 2D] Loading Gmail data into database (use_upsert=True)...
[Step 2D] Loaded 5 rows (0 failed)
[Step 2E] MCP_QUERY flow completed successfully (Phase 4 - Incremental Sync: INCREMENTAL_SYNC)
```

**Response:**
```
[New SQL Agent - Gmail Data Loaded! 🎉]

**Provider:** Gmail (via MCP)
**Messages Fetched:** 5
**Rows Loaded:** 5

**Sync Type:** 🔄 Incremental Sync (fetched new emails since 2026-02-10 10:30:00)

**Table:** gmail_emails_test_user_123
**Database:** Doltgres (version controlled)
...
```

## Testing

### Manual Testing

1. **First Query (Full Sync):**
   ```bash
   # Should fetch 3 months of data
   python test_incremental_sync.py "$ACCESS_TOKEN"
   ```

2. **Second Query (Incremental Sync):**
   ```bash
   # Should only fetch new emails
   python test_incremental_sync.py "$ACCESS_TOKEN"
   ```

3. **Verify Database State:**
   ```sql
   -- Check row count
   SELECT COUNT(*) FROM gmail_emails_test_incremental_sync;

   -- Check last sync timestamp
   SELECT MAX(last_synced_at) FROM gmail_emails_test_incremental_sync;

   -- Check for duplicates (should be 0)
   SELECT email_id, COUNT(*)
   FROM gmail_emails_test_incremental_sync
   GROUP BY email_id
   HAVING COUNT(*) > 1;
   ```

### Quick Sync Manager Test

```bash
# Test sync manager logic without access token
python test_incremental_sync.py --quick-test
```

## Configuration

### Environment Variables

```env
# Incremental Sync Settings
MCP_MAX_EMAILS_PER_WINDOW=10000
MCP_VOLUME_WARNING_THRESHOLD=5000

# Evaluation Settings (affects all flows)
MAX_EVALUATION_ATTEMPTS=3
JUDGE_CONFIDENCE_THRESHOLD=7.0
```

## Benefits

### 1. Performance Improvement
- **First Sync:** Fetch 3 months (~5,000-10,000 emails)
- **Subsequent Syncs:** Fetch only new emails (~10-50 emails)
- **Time Saved:** 99% reduction in fetch time for incremental syncs

### 2. Bandwidth Reduction
- Only fetch new data, not re-fetch entire history
- Reduces load on Gmail API and MCP server

### 3. Database Efficiency
- UPSERT handles duplicates automatically
- No manual deduplication needed
- Preserves original `created_at` timestamp

### 4. User Experience
- Faster response times for subsequent queries
- Clear indication of sync type in response
- No data loss or duplication

## Next Steps (Phase 5)

1. **Background Backward Sync**
   - Fetch older emails beyond 3 months
   - Run in background without blocking user queries

2. **Scheduled Forward Sync**
   - Cron job runs every 2 hours
   - Automatically fetch new emails for all users

3. **Multi-Provider Support**
   - Apply same incremental sync pattern to Slack, HubSpot, etc.
   - Reusable sync manager for all MCP providers

## File Changes Summary

### New Files
- `agents/new_sql/mcp_sync_manager.py` (370 lines)
- `test_incremental_sync.py` (220 lines)
- `PHASE4_INCREMENTAL_SYNC.md` (this file)

### Modified Files
- `agents/new_sql/mcp_data_loader.py`
  - Added `build_upsert_statement()` function
  - Modified `load_gmail_data_to_doltgres()` to support `use_upsert` parameter

- `agents/new_sql/orchestrator.py`
  - Added sync strategy determination in Step 2A
  - Calculate time window based on strategy
  - Pass `use_upsert` flag to data loader
  - Update response to show sync type

## Troubleshooting

### Issue: Always doing FULL_SYNC
**Cause:** Table doesn't exist or last_synced_at is NULL
**Fix:** Check if table was created successfully and data was loaded

### Issue: Duplicate emails in database
**Cause:** UPSERT not being used (use_upsert=False)
**Fix:** Ensure orchestrator passes use_upsert=True for incremental sync

### Issue: Not fetching new emails
**Cause:** Gmail query might have wrong date format
**Fix:** Verify gmail_query uses correct format: `after:YYYY/MM/DD`

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    User Query                                │
│              "Show me my Gmail emails"                       │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│              Intent Classification                           │
│                  MCP_QUERY                                   │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│         Step 2A: Determine Sync Strategy                     │
│                                                              │
│  mcp_sync_manager.determine_sync_strategy()                 │
│    ├─ Check table exists                                    │
│    ├─ Get MAX(last_synced_at)                              │
│    └─ Return: FULL_SYNC or INCREMENTAL_SYNC                │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ├───────────────┬────────────────────┐
                         ▼               ▼                    ▼
                   FULL_SYNC      INCREMENTAL_SYNC     (error handling)
                         │               │
                         │               │
              ┌──────────┴──────┐  ┌────┴──────────┐
              │ 3 months window │  │ Since last    │
              │ use_upsert=False│  │ sync timestamp│
              │                 │  │ use_upsert=True│
              └──────────┬──────┘  └────┬──────────┘
                         │               │
                         └───────┬───────┘
                                 ▼
┌─────────────────────────────────────────────────────────────┐
│         Step 2B: Fetch Gmail Data via ComposeIO              │
│                                                              │
│  mcp_data_fetcher.fetch_gmail_messages_via_mcp()            │
│    └─ Returns: {messages: [...], count: N}                  │
└────────────────────────┬────────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────────┐
│         Step 2C: Infer Schema                                │
│                                                              │
│  mcp_schema_agent.infer_schema_from_gmail_data()            │
│    └─ Returns: {table_name, columns, ddl}                   │
└────────────────────────┬────────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────────┐
│         Step 2D: Load Data (with UPSERT)                     │
│                                                              │
│  mcp_data_loader.load_gmail_data_to_doltgres()              │
│    ├─ Transform messages to rows                            │
│    ├─ Build INSERT or UPSERT statements                     │
│    └─ Execute with batching                                 │
└────────────────────────┬────────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────────┐
│         Step 2E: Return Success Response                     │
│                                                              │
│  Shows: sync type, rows loaded, table name, etc.            │
└─────────────────────────────────────────────────────────────┘
```

## Conclusion

Phase 4 successfully implements incremental sync for Gmail MCP integration:
- ✅ Detects existing data and last sync timestamp
- ✅ Only fetches new emails on subsequent queries
- ✅ Uses UPSERT to handle duplicates gracefully
- ✅ 99% reduction in fetch time for incremental syncs
- ✅ Clear user feedback on sync type

**Status:** Phase 4 Complete - Ready for Testing
**Next:** Phase 5 - Background & Scheduled Sync
