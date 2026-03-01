# MCP Flow - new_sql Agent System

## What Is This?

The system lets users ask questions in plain English about their own data — emails, website traffic, uploaded files, or existing databases. It understands the question, fetches the right data, loads it into a local database, runs SQL, and returns a human-readable answer.

---

## Use Cases

| Use Case | Provider | Example Query |
|---|---|---|
| Email Analytics | Gmail | "Show me my unread emails from last week" |
| Website Analytics | Google Analytics 4 | "Show me sessions by country last 30 days" |
| CSV Upload | File Upload | "Load this sales data and show revenue by region" |
| SQL Query | Existing DB | "Show customers by education level" |

---

## High-Level Flow

Every user query goes through the same starting point — the **Intent Agent** — which reads the message and decides which path to take:

```
User sends a message
         |
         v
   Intent Agent classifies it
         |
    ┌────┴────────────────────────┐
    |                             |
INJECTION                    MCP_QUERY              OUTPUT
(user uploaded a CSV)        (Gmail / GA4 query)    (query on existing data)
    |                             |                      |
Schema is inferred           Live data is fetched    Dataset Router finds
Data is loaded into DB       and loaded into DB      the right table
    |                             |                      |
    └────────────────┬────────────┘                      |
                     v                                    v
              SQL Agent runs the query          SQL Agent runs the query
                     |                                    |
              Judge Agent scores it             Judge Agent scores it
                     |                                    |
              Response returned to user         Response returned to user
```

---

## MCP_QUERY Flow — Step by Step

This is the most interesting flow. When a user asks about their Gmail or Google Analytics data, here is exactly what happens:

---

### Step 1 — Understanding the Question

The Intent Agent reads the user's message and figures out:
- Is this a Gmail question or a Google Analytics question?
- What data are they looking for? (metrics, time range, filters)
- For GA4: which property ID to use?

If the user already specified the property ID in a previous message in the same session, it is remembered automatically so they don't have to repeat it.

---

### Step 2 — Should We Fetch All Data or Just New Data?

Before fetching anything, the system checks the local database to decide how much data to pull:

**First time ever (no table exists):**
- Fetch everything — last 3 months for Gmail, last 90 days for GA4
- This is called a **Full Sync**

**Already have data (table exists with rows):**
- Only fetch new data since the last time we synced
- This is called an **Incremental Sync**
- Gmail: fetches only emails after the last sync timestamp (with a 1-minute overlap to avoid missing anything)
- GA4: always re-fetches the last 3 days because Google Analytics data can change retroactively for up to 48 hours (attribution updates)

This makes subsequent queries much faster — instead of fetching thousands of records, only new ones are fetched.

---

### Step 3 — Fetching the Live Data

The system connects to **ComposeIO** — a gateway service that handles authentication and communication with external APIs.

**For Gmail:**
- Sends a query like `after:2026/02/16` with a page size of 100 emails
- Keeps fetching pages until there are no more results or the limit is reached
- Adds a small 0.1 second pause between pages to respect rate limits
- Handles the case where the user hasn't connected Gmail yet — returns a connection link

**For Google Analytics:**
- Sends a report request with the property ID, metrics (like sessions, pageviews), dimensions (like country, device), and date range
- Returns a flat list of rows, one per dimension combination

If the user is not connected to the service yet, the system returns a link for them to authorize the connection and asks them to try again.

---

### Step 4 — Mapping the Data to a Database Table

The raw API response (JSON) needs to be mapped into proper database columns before it can be stored and queried.

**For Gmail**, the schema is fixed and standardized. Every Gmail table has the same columns:
- `email_id` — unique ID for each email (used to prevent duplicates)
- `from_email`, `to_email`, `subject`, `date` — standard email fields
- `snippet` — preview text
- `body_text`, `body_html` — full email content
- `is_unread`, `is_sent` — boolean flags derived from Gmail labels
- `labels` — array of all Gmail labels on the email
- `raw_json` — the full original API response stored as JSON, for future extensibility
- `last_synced_at` — when this row was last fetched (drives incremental sync logic)
- `created_at` — when the row was first inserted (never changes, for audit trail)

Each user gets their own isolated table named after their session, so one user's data never mixes with another's.

**For Google Analytics**, the schema is dynamic — columns are inferred from which metrics and dimensions were requested. Each report request can return different columns depending on what the user asked for.

---

### Step 5 — Loading into the Database

Once the schema is ready, data is inserted into the local **Doltgres** database in batches of 100 rows.

To handle the overlap window in incremental sync (where the same email might be returned twice), the system uses an **UPSERT** strategy:
- If a row with the same `email_id` already exists, skip it silently
- If it's a new row, insert it
- This means no errors, no duplicates, and no data loss

After loading, the row count and any failures are logged.

---

### Step 6 — Running the SQL Query

Now that the data is in the database, the **SQL Agent** takes over. It knows:
- Which table the data was loaded into
- What columns are available
- What the user originally asked

It generates a SQL query, executes it against the local database, and formats the results into a readable answer.

---

### Step 7 — Quality Check

Before returning the answer to the user, the **Judge Agent** evaluates the response:
- Scores it from 0 to 10 based on relevance, accuracy, and completeness
- If the score is 7.0 or above → the response is returned and saved to the Knowledge Base for future learning
- If below 7.0 → the SQL Agent tries again (up to 3 attempts total)
- If all attempts fail → the best available response is returned with a warning

---

## Gmail — Complete Example

```
User: "Show me my unread emails from last week"

1. Intent Agent
   → Detected: Gmail query
   → Type: MCP_QUERY

2. Sync Manager
   → Table gmail_emails_abc123 already exists with 200 rows
   → Strategy: INCREMENTAL_SYNC
   → Only fetch emails after: 2026-02-16 09:59:00

3. Gmail Fetcher
   → Asks ComposeIO for emails matching: after:2026/02/16
   → Gets back 47 emails across 1 page

4. Data Loader
   → UPSERTs 47 rows (5 were duplicates from overlap, skipped)
   → 42 new rows added

5. SQL Agent
   → Runs: SELECT * FROM gmail_emails_abc123
           WHERE is_unread = TRUE
           AND date >= NOW() - INTERVAL '7 days'
   → Finds 12 matching emails

6. Judge Agent
   → Scores the response: 8.5 / 10 → PASS

7. Response to User
   "You have 12 unread emails from last week:
    1. From: boss@company.com — Q1 Review Meeting
    2. From: hr@company.com — Benefits Update
    ..."
```

---

## Google Analytics — Complete Example

```
User: "Show me sessions by country from GA property 123456789"

1. Intent Agent
   → Detected: Google Analytics query
   → Extracted property_id: 123456789
   → Saved to session state for follow-up questions

2. Sync Manager
   → No table exists yet
   → Strategy: FULL_SYNC
   → Time window: last 90 days

3. GA Fetcher
   → Asks ComposeIO for GA4 report
   → property: 123456789, metric: sessions, dimension: country
   → Gets back 150 rows (one per country)

4. Schema Inference
   → Dynamically creates columns based on the returned data
   → Table: ga_report_abc123

5. Data Loader
   → UPSERTs 150 rows into ga_report_abc123

6. SQL Agent
   → Runs: SELECT country, SUM(sessions) as total_sessions
           FROM ga_report_abc123
           GROUP BY country
           ORDER BY total_sessions DESC

7. Judge Agent
   → Scores: 9.0 / 10 → PASS → Saved to Knowledge Base

8. Response to User
   "Top countries by sessions:
    1. United States: 45,320
    2. India: 12,450
    3. United Kingdom: 8,900
    ..."
```

---

## Incremental Sync — Why It Matters

```
First sync (Full):
  Fetches 3 months of Gmail or 90 days of GA4 data
  May take 30-60 seconds for large accounts
  Loads thousands of rows

All subsequent syncs (Incremental):
  Only fetches data since the last sync
  Takes < 5 seconds
  Loads only new rows, skips duplicates automatically

Performance improvement: ~99% faster after the first sync
```

---

## Technology Behind It

| What | How |
|---|---|
| External API Gateway | ComposeIO handles OAuth, rate limiting, and API calls to Gmail and GA4 |
| Local Database | Doltgres — PostgreSQL-compatible database with built-in git-style version control |
| Agent Framework | Agno — Python framework for building multi-agent AI systems |
| Language Model | DeepSeek V3.2 — used for intent classification, SQL generation, and response synthesis |
| Knowledge Search | PgVector — stores past successful queries and retrieves similar ones to improve future answers |
| Authentication | JWT tokens — each user has their own token, and ComposeIO uses it to fetch only their data |
