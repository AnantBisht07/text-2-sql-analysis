# Data Loading & Sync — Complete Documentation

This document explains exactly how data gets loaded into the database and kept in sync — both for MCP providers (Gmail, Google Analytics etc.) and for CSV dataset uploads.

---

## Two Types of Data Loading

| Type | Trigger | Example |
|---|---|---|
| **MCP Load** | User asks a question about Gmail or GA4 | "Show me my unread emails" |
| **Dataset Load** | User uploads a CSV file | "Load this sales data" |

Both end up in the same place — **Doltgres database** — but the path to get there is different.

---

# PART 1 — MCP Data Loading (Gmail & Google Analytics)

## When Does It Trigger?

Every time the user asks a Gmail, GA4 etc question, the system:
1. Fetches fresh data from the API
2. Loads it into the database
3. Runs SQL on it
4. Returns the answer

The user doesn't manually trigger a sync — it happens automatically on every query.

---

## Gmail — Full Load & Sync Flow

### First Time (Full Sync)

```
User: "Show me my emails from last week"
              |
              v
[1] Check DB: Does table gmail_emails_{session_id} exist?
              → NO
              |
              v
[2] Decide: FULL SYNC
    → Fetch last 3 months of emails
    → Time window: after:2025/11/24  (today - 91 days, +1 day buffer)
              |
              v
[3] Fetch from ComposeIO (paginated):
    Page 1: GMAIL_FETCH_EMAILS { q: "after:2025/11/24", max_results: 100 }
    Page 2: GMAIL_FETCH_EMAILS { q: "after:2025/11/24", max_results: 100, pageToken: "xyz" }
    Page 3: ...keep going until no more pages or 10,000 email limit
    → 0.1 second pause between pages (rate limiting)
              |
              v
[4] Schema: Create table gmail_emails_{session_id}
    Columns: email_id, thread_id, from_email, to_email,
             subject, date, snippet, body_text, body_html,
             is_unread, is_sent, labels, raw_json,
             last_synced_at, created_at
    Primary Key: email_id
              |
              v
[5] Load data in batches of 100 rows:
    INSERT INTO gmail_emails_{session_id} (...) VALUES (...)
    ON CONFLICT (email_id) DO NOTHING
    → Commit every 100 rows
    → Track: rows_loaded, rows_failed
              |
              v
[6] SQL Agent queries the loaded data
[7] Judge Agent scores the response
[8] Return answer to user
```

---

### Second Time Onwards (Incremental Sync)

```
User: "Show me my emails from last week"  (again)
              |
              v
[1] Check DB: Table gmail_emails_{session_id} exists? → YES
    Row count > 0? → YES
    last_synced_at = 2026-02-20 10:00:00
              |
              v
[2] Decide: INCREMENTAL SYNC
    → Only fetch emails since last sync
    → Time window: after:2026/02/20  (last_synced_at - 1 minute overlap)
    → The 1-minute overlap catches any emails that might have been
      missed at the boundary due to clock differences
              |
              v
[3] Fetch from ComposeIO:
    GMAIL_FETCH_EMAILS { q: "after:2026/02/20", max_results: 100 }
    → Much faster — only new emails fetched (e.g. 5 new emails vs 500)
              |
              v
[4] UPSERT into existing table:
    INSERT INTO gmail_emails_{session_id} (...) VALUES (...)
    ON CONFLICT (email_id) DO NOTHING
    → If email already exists: skip silently (no error, no duplicate)
    → If new email: insert it
              |
              v
[5] SQL Agent queries → Judge scores → Return answer
```

---

## Google Analytics — Full Load & Sync Flow

### First Time (Full Sync)

```
User: "Show sessions by country from property 123456789"
              |
              v
[1] Check DB: Does table ga_report_{session_id} exist? → NO
              |
              v
[2] Decide: FULL SYNC
    → Fetch last 90 days of GA4 data
    → Date range: 90daysAgo → today
              |
              v
[3] Extract from user query:
    property_id: 123456789  (saved to session state for follow-up questions)
    metrics: sessions  (auto-detected or from query)
    dimensions: country  (auto-detected or from query)
              |
              v
[4] Fetch from ComposeIO:
    GOOGLE_ANALYTICS_GENERATE_REPORT {
      property_id: 123456789,
      metrics: "sessions",
      dimensions: "country",
      start_date: "90daysAgo",
      end_date: "today"
    }
    → Returns 150 rows (one per country)
              |
              v
[5] Schema: Dynamically inferred from GA4 response
    → Columns depend on which metrics/dimensions were requested
    → Table: ga_report_{session_id}
              |
              v
[6] Load data with UPSERT (batches of 100 rows)
              |
              v
[7] SQL Agent queries → Judge scores → Return answer
```

### Second Time (Incremental with 3-Day Resync)

```
User: "Show me sessions by device"  (follow-up in same session)
              |
              v
[1] Check DB: Table exists, has data, last_synced_at = yesterday
              |
              v
[2] Decide: INCREMENTAL SYNC
    BUT: GA4 data is mutable for ~48 hours (attribution updates)
    So: Always re-fetch the last 3 days regardless
    → Date range: 3daysAgo → today
              |
              v
[3] Fetch fresh 3-day window from GA4
[4] UPSERT into existing table (updates changed rows, inserts new ones)
[5] SQL Agent queries → Judge scores → Return answer
```

---

## Background Sync (Gmail only)

After the initial 3-month full sync, two background workers run silently:

### Backward Sync (fetch older emails)
```
Runs immediately after initial sync (in background, non-blocking):

Batch 1: Aug 2025 → Nov 2025  (3 months before initial window)
  Wait for batch to complete
Batch 2: May 2025 → Aug 2025
  Wait for batch to complete
Batch 3: Feb 2025 → May 2025
  ...continue until 2 years back or limit reached

Max per batch: 10,000 emails
User doesn't wait — this runs while they use the app normally
```

### Forward Sync (keep data fresh automatically)
```
Runs every 2 hours in background:

Every 2 hours:
  → Check last_synced_at from database
  → Fetch emails since that timestamp
  → UPSERT up to 1,000 new emails
  → Update last_synced_at
  → Sleep 2 hours
  → Repeat

This keeps Gmail data fresh without the user asking
```

---

## Sync Decision Logic (Summary)

```
Does the table exist?
    NO  → FULL SYNC (fetch 3 months / 90 days)

Table exists but empty?
    YES → FULL SYNC

Table has data but no last_synced_at?
    → FULL SYNC (safety re-sync)

Table has data + last_synced_at?
    Gmail → INCREMENTAL (fetch since last_synced_at - 1 min)
    GA4   → INCREMENTAL (always re-fetch last 3 days)
```

---

# PART 2 — Dataset Loading (CSV Upload)

## When Does It Trigger?

When the user uploads a CSV file through the chat API (`/api/v1/chat/upload`).

---

## CSV Upload — Full Flow

```
User uploads: sales_data.csv + message "Load this sales data"
              |
              v
[1] Intent Agent: Detects INJECTION (data upload intent)
              |
              v
[2] Schema Agent: Analyze the CSV file
    - Reads all rows using pandas
    - Detects data types for each column:
        "revenue" → DECIMAL(10,2)
        "date"    → DATE
        "name"    → VARCHAR(255)
        "active"  → BOOLEAN  (yes/no/true/false values)
    - Generates table name from filename: sales_data
    - Generates CREATE TABLE DDL
              |
              v
[3] Schema Judge: Evaluates schema quality (score 0-10)
    - Is the DDL correct SQL?
    - Are data types appropriate?
    - Are column names clean?
    Score ≥ 7.0 → Accept
    Score < 7.0 → Retry schema inference (up to 3 attempts)
    Still failing → Accept best attempt with warning
              |
              v
[4] Data Loader: Load CSV into Doltgres
    - Reads CSV row by row
    - Escapes all values (handles quotes, nulls, special chars)
    - Builds raw SQL INSERT statements
      (parameterized queries don't work reliably in Doltgres)
    - Inserts in batches of 100 rows
    - Commits every 100 rows
    - Tracks: rows_loaded, rows_failed
              |
              v
[5] Schema Registry: Register the new table
    - Saves table name, columns, row count, user_id
    - Makes it discoverable for future queries
              |
              v
[6] Dolt Commit: Version control snapshot
    - Creates a git-style commit in Doltgres
    - Message: "Loaded public.sales_data: 5000 rows from sales_data.csv"
    - Returns commit hash
              |
              v
[7] Return success response to user:
    "✅ Data loaded successfully!
     Table: sales_data
     Rows: 5,000
     Columns: 12
     Version: abc1234..."
              |
              v
[8] User can now query it:
    "Show me top 10 products by revenue"
    → Goes through OUTPUT flow → SQL Agent queries sales_data table
```

---

## Data Type Inference Rules (CSV)

| CSV Value Examples | Detected SQL Type |
|---|---|
| `1`, `42`, `1000` | `INTEGER` |
| `3.14`, `19.99`, `0.5` | `DECIMAL(10,2)` |
| `2026-01-01`, `Jan 1 2026` | `DATE` |
| `yes`, `no`, `true`, `false`, `1`, `0` | `BOOLEAN` |
| Short text (< 255 chars) | `VARCHAR(255)` |
| Long text (> 255 chars) | `TEXT` |
| Mixed/uncertain | `VARCHAR(255)` (safe default) |

---

## Doltgres-Specific Rules (Important)

Doltgres is **not standard PostgreSQL**. The entire loading system is built around these known limitations:

### 1. No PL/pgSQL — No DO $$ blocks
```sql
-- DOES NOT WORK in Doltgres:
DO $$ BEGIN ... END $$;
-- Must use plain individual SQL statements only
```

### 2. No CASCADE on DROP TABLE
```sql
-- DOES NOT WORK:
DROP TABLE ai.projects CASCADE;
-- Must drop child tables first, then parent:
DROP TABLE ai.project_access;  -- child (has FK pointing to projects)
DROP TABLE ai.projects;        -- parent
```

### 3. UPSERT — Only DO NOTHING (no EXCLUDED)
```sql
-- DOES NOT WORK in Doltgres:
ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name;
-- Only this works:
ON CONFLICT (id) DO NOTHING;
```
This is why incremental sync skips duplicates silently instead of updating them.

### 4. No Parameterized Queries
```sql
-- DOES NOT WORK reliably in Doltgres:
cursor.execute("INSERT INTO t VALUES (%s, %s)", (val1, val2))
-- Must build raw SQL strings manually:
cursor.execute("INSERT INTO t VALUES ('val1', 'val2')")
```
Single quotes inside values are escaped by doubling them:
```
O'Brien  →  'O''Brien'
```

### 5. Identifier Length — Max 63 Characters
Table and column names auto-truncated to 63 chars. This is why session IDs in table names get cut off.

### 6. Supported Data Types
| Supported | Not Supported |
|---|---|
| VARCHAR, TEXT, CHAR | RANGE types |
| INTEGER, BIGINT, SMALLINT | GEOMETRY / PostGIS |
| BOOLEAN | User-defined types |
| TIMESTAMP, DATE, TIME | Some advanced PG types |
| DECIMAL, NUMERIC, JSONB, JSON | |
| TEXT[] (arrays) | |

### 7. Built-in Dolt System Tables (Read-Only, Cannot Drop)
Every schema automatically gets these git-internals — cannot be removed:
```
dolt_commits, dolt_log, dolt_branches, dolt_diff,
dolt_status, dolt_conflicts, dolt_remotes, dolt_tags
```
If `DROP SCHEMA` fails with "objects depend on it" — these are the reason. The schema itself cannot be fully dropped because Doltgres owns these tables inside it.

---

## Error Handling

| Situation | What Happens |
|---|---|
| Row fails to insert | Log error, skip row, continue with next |
| Schema score < 7 after 3 attempts | Accept best schema, add warning to response |
| Dolt commit fails | Log warning, data is still loaded (commit is optional) |
| File too large (> 50MB) | Return error before processing |
| Invalid CSV format | Return error with helpful message |
| Duplicate table name | Schema Registry handles gracefully |

---

## Summary Comparison

| | MCP (Gmail/GA4) | Dataset (CSV) |
|---|---|---|
| Trigger | User query | File upload |
| Schema | Fixed (Gmail) / Dynamic (GA4) | Inferred by Schema Agent |
| Load method | UPSERT (handles duplicates) | INSERT (raw SQL) |
| Batch size | 100 rows | 100 rows |
| Version control | No Dolt commit | Dolt commit created |
| Re-sync | Automatic (incremental) | No re-sync (static file) |
| Background sync | Yes (Gmail only) | No |
| Table naming | `gmail_emails_{session_id}` / `ga_report_{session_id}` | `{filename}` |
| Schema validation | No judge | Schema Judge (0-10 score) |
