# OpenAnalyst Text-2-SQL — Claude Code Knowledge Base

> This file is automatically read by Claude Code at the start of every session.
> It teaches Claude the full MCP integration architecture so it can implement, extend, and debug the system autonomously.

---

## Project Identity

- **Stack:** FastAPI + Doltgres (PostgreSQL-compatible) + Qdrant + ComposeIO MCP + OpenRouter
- **Database host:** localhost:5433 (Doltgres, NOT standard Postgres 5432)
- **DB name:** postgres, user: postgres, password: password
- **Models:** Intent → deepseek/deepseek-chat, Judge → openai/gpt-4o-mini, Analysis → claude-sonnet (via OpenRouter)
- **Entry point:** `api/v1/chat.py` → `agents/new_sql/orchestrator.py::new_sql_orchestrator()`
- **Feature flag:** `ENABLE_NEW_SQL_AGENT=true` in `.env` activates the multi-agent system

---

## The 3 Query Flows (Always Route Through Orchestrator)

```
User message → orchestrator.py → intent_agent classifies → routes to one of:

  1. INJECTION   → CSV/file upload → schema_agent → data_loader → register
  2. OUTPUT      → DB query       → evaluation_loop → judge → kb save
  3. MCP_QUERY   → Live data      → sync_manager → fetcher → loader → SQL
```

---

## MCP Flow — The Critical Architecture to Know

The MCP flow is the most complex. It handles **live external data sources** (Gmail, Google Analytics 4, BigQuery). Every new integration MUST follow the exact same 7-step pattern.

### The 7-Step MCP Pattern (MUST follow for every provider)

```
Step 2A: Load/Create Session State
Step 2B: Determine Sync Strategy (FULL vs INCREMENTAL)
Step 2C: Fetch Data from Provider via MCP
Step 2D: Infer Schema from fetched data
Step 2E: Load Data to Doltgres (with UPSERT or bulk insert)
Step 2F: Update Session State (save table_name, last_sync_at)
Step 2G: Execute SQL via Evaluation Loop (or Deep Analysis)
```

All implemented inside `agents/new_sql/orchestrator.py` in the `MCP_QUERY` branch.

---

## File Roles — MCP Pipeline

| File | Role | Key Function |
|------|------|-------------|
| `agents/new_sql/orchestrator.py` | Main router, contains all 7 steps for each provider | `new_sql_orchestrator()` |
| `agents/new_sql/intent_agent.py` | Classifies query type + provider + analysis_mode | `classify_intent_async()` |
| `agents/new_sql/mcp_sync_manager.py` | Decides FULL vs INCREMENTAL sync | `determine_sync_strategy()` |
| `agents/new_sql/mcp_data_fetcher.py` | Fetches Gmail emails via ComposeIO | `fetch_emails_via_mcp()` |
| `agents/new_sql/mcp_schema_agent.py` | Infers schema from fetched Gmail data | `infer_schema_from_messages()` |
| `agents/new_sql/mcp_data_loader.py` | Loads Gmail emails to Doltgres with UPSERT | `load_emails_to_doltgres()` |
| `agents/new_sql/ga_data_fetcher.py` | Fetches GA4 data via Google Analytics API | `fetch_ga_reports_via_mcp()` |
| `agents/new_sql/ga_schema_agent.py` | Infers schema from GA4 rows | `infer_schema_from_ga_data()` |
| `agents/new_sql/ga_data_loader.py` | Loads GA4 data to Doltgres | `load_ga_data_to_doltgres()` |
| `agents/new_sql/bigquery_data_fetcher.py` | Fetches BigQuery results | `fetch_bigquery_data_via_mcp()` |
| `agents/new_sql/bigquery_schema_agent.py` | Schema from BQ data | `infer_schema_from_bigquery_data()` |
| `agents/new_sql/bigquery_data_loader.py` | Loads BQ data to Doltgres | `load_bigquery_data_to_doltgres()` |
| `agents/new_sql/state_manager.py` | Persists session (table name, last sync) | `SessionStateManager.load_or_create()` |
| `agents/new_sql/evaluation_loop.py` | SQL generation + judge evaluation + KB save | `evaluate_with_retry()` |
| `agents/new_sql/deep_analysis_agent.py` | 3-phase: 50+ queries → 200 insights | `generate_comprehensive_insights()` |
| `agents/new_sql/kb_manager.py` | Save/search SQL query knowledge base | `save_query_to_kb()`, `search_knowledge_base()` |

---

## Adding a NEW MCP Provider — Step-by-Step Playbook

When the user asks to add a new integration (e.g., Slack, HubSpot, Stripe), follow this exact pattern:

### Step 1: Register Provider in Intent Agent

File: `agents/new_sql/intent_agent.py`

Add the new provider name to the system prompt examples:
```python
# In the MCP_QUERY examples section, add:
# - "show my slack messages" → provider: "slack"
# - "get hubspot contacts" → provider: "hubspot"
```

Add to the provider detection keywords in `orchestrator.py`:
```python
is_slack_query = mcp_provider == "slack"
if not is_slack_query:
    is_slack_query = any(keyword in message_lower for keyword in [
        "slack", "slack message", "slack channel"
    ])
```

### Step 2: Create Data Fetcher

File: `agents/new_sql/{provider}_data_fetcher.py`

```python
"""
{Provider} Data Fetcher
Fetches {Provider} data via ComposeIO MCP.
"""
import os
import json
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

async def fetch_{provider}_data_via_mcp(
    access_token: str,
    time_window: Optional[Dict] = None,
    max_results: int = 1000,
    **kwargs
) -> Dict[str, Any]:
    """
    Fetch {provider} data via ComposeIO MCP server.

    Returns:
        {
            "status": "success" | "error",
            "rows": List[Dict],
            "count": int,
            "message": str
        }
    """
    try:
        # Import MCP toolkit
        from composio_agno import Action, ComposioToolSet

        toolset = ComposioToolSet(api_key=access_token)

        # Call the MCP action
        response = toolset.execute_action(
            action=Action.{PROVIDER}_{FETCH_ACTION},
            params={
                "limit": max_results,
                # ... provider-specific params
            }
        )

        rows = _parse_response(response)

        return {
            "status": "success",
            "rows": rows,
            "count": len(rows),
            "message": f"Fetched {len(rows)} records"
        }

    except Exception as e:
        logger.error(f"[{Provider} Fetcher] Error: {e}")
        return {
            "status": "error",
            "rows": [],
            "count": 0,
            "message": str(e)
        }
```

### Step 3: Create Schema Agent

File: `agents/new_sql/{provider}_schema_agent.py`

```python
"""
{Provider} Schema Agent
Infers SQL schema from fetched {Provider} data.
"""

def infer_schema_from_{provider}_data(
    rows: list,
    table_name: str
) -> Dict[str, Any]:
    """
    Analyze row structure, map to SQL types, generate DDL.

    Type mapping rules (follow same as other agents):
    - string fields → TEXT
    - numeric fields → NUMERIC or INTEGER
    - date/time fields → TIMESTAMP
    - boolean fields → BOOLEAN
    """
    if not rows:
        return {"status": "error", "message": "No rows to infer schema from"}

    sample = rows[0]
    columns = []

    for field_name, value in sample.items():
        sql_type = _infer_type(value)
        safe_name = field_name.lower().replace(" ", "_").replace("-", "_")
        columns.append({"name": safe_name, "type": sql_type, "original": field_name})

    return {
        "status": "success",
        "table_name": table_name,
        "columns": columns,
        "row_count": len(rows)
    }

def generate_{provider}_create_table_ddl(schema_metadata: Dict) -> str:
    """Generate CREATE TABLE IF NOT EXISTS DDL — no vector columns, Doltgres compatible."""
    table = schema_metadata["table_name"]
    columns = schema_metadata["columns"]

    col_defs = ["    id SERIAL PRIMARY KEY"]
    for col in columns:
        col_defs.append(f"    {col['name']} {col['type']}")

    # Always add sync tracking columns
    col_defs.append("    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
    col_defs.append("    last_synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP")

    return f"CREATE TABLE IF NOT EXISTS {table} (\n" + ",\n".join(col_defs) + "\n);"
```

### Step 4: Create Data Loader

File: `agents/new_sql/{provider}_data_loader.py`

```python
"""
{Provider} Data Loader
Loads {Provider} data to Doltgres using UPSERT pattern.
"""
import os
import psycopg2
from typing import List, Dict, Any

def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 5433)),
        database=os.getenv("DB_DATABASE", "postgres"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASS", "password")
    )

def load_{provider}_data_to_doltgres(
    rows: List[Dict],
    schema_metadata: Dict,
    table_name: str,
    ddl: str,
    use_upsert: bool = True,
    unique_key: str = "{provider}_id"  # The unique field for UPSERT
) -> Dict[str, Any]:
    """
    Load rows to Doltgres.

    CRITICAL RULES:
    1. Always use UPSERT (ON CONFLICT DO UPDATE) to prevent duplicates
    2. Never update created_at on UPSERT (preserves original load time)
    3. Always update last_synced_at on UPSERT
    4. Use psycopg2 (NOT psycopg3 / asyncpg) — Doltgres compatibility
    5. Commit in batches of 100 rows for performance
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Create table
        cursor.execute(ddl)
        conn.commit()

        columns = [col["name"] for col in schema_metadata["columns"]]

        if use_upsert:
            # Build UPSERT — exclude created_at from UPDATE clause
            update_cols = [c for c in columns if c not in [unique_key, "created_at"]]
            update_clause = ", ".join([f"{c} = EXCLUDED.{c}" for c in update_cols])

            sql = f"""
            INSERT INTO {table_name} ({", ".join(columns)}, last_synced_at)
            VALUES ({", ".join(["%s"] * len(columns))}, NOW())
            ON CONFLICT ({unique_key}) DO UPDATE SET
                {update_clause},
                last_synced_at = EXCLUDED.last_synced_at
            """
        else:
            sql = f"""
            INSERT INTO {table_name} ({", ".join(columns)}, last_synced_at)
            VALUES ({", ".join(["%s"] * len(columns))}, NOW())
            """

        loaded = 0
        for i, row in enumerate(rows):
            values = [row.get(col["original"], None) for col in schema_metadata["columns"]]
            cursor.execute(sql, values)
            loaded += 1
            if i % 100 == 0:
                conn.commit()

        conn.commit()
        return {"status": "success", "rows_loaded": loaded}

    except Exception as e:
        conn.rollback()
        return {"status": "error", "message": str(e)}
    finally:
        cursor.close()
        conn.close()
```

### Step 5: Wire Into Orchestrator

File: `agents/new_sql/orchestrator.py` — inside the `MCP_QUERY` branch

Find the BigQuery detection block (around line 436) and add after it:

```python
# Check for {Provider} Intent
is_{provider}_query = mcp_provider == "{provider}"
if not is_{provider}_query:
    is_{provider}_query = any(keyword in message_lower for keyword in [
        "{provider}", "{keyword1}", "{keyword2}"
    ])

if is_{provider}_query:
    logger.info("[Orchestrator] Detected {Provider} intent")

    # Follow the 7-step pattern exactly:

    # STEP 2A: Load session state
    from agents.new_sql.state_manager import SessionStateManager, create_workflow_state_from_session, update_session_from_workflow
    session_state = SessionStateManager.load_or_create(session_id)
    workflow_state = create_workflow_state_from_session(session_state, message)

    # STEP 2B: Sync strategy
    from agents.new_sql.mcp_sync_manager import determine_sync_strategy
    safe_id = str(session_id).replace("-", "_")[:20]
    table_name = session_state.table_name or f"{provider}_data_{safe_id}"
    sync_strategy = determine_sync_strategy(table_name=table_name, schema_name="public", provider="{provider}")

    # STEP 2C: Fetch data
    from agents.new_sql.{provider}_data_fetcher import fetch_{provider}_data_via_mcp
    fetch_result = await fetch_{provider}_data_via_mcp(access_token=access_token)

    if fetch_result["status"] != "success" or not fetch_result["rows"]:
        return "Could not fetch {Provider} data. Check your connection."

    rows = fetch_result["rows"]

    # STEP 2D: Schema inference
    from agents.new_sql.{provider}_schema_agent import infer_schema_from_{provider}_data, generate_{provider}_create_table_ddl
    schema_metadata = infer_schema_from_{provider}_data(rows, table_name)
    ddl = generate_{provider}_create_table_ddl(schema_metadata)

    # STEP 2E: Load to Doltgres
    from agents.new_sql.{provider}_data_loader import load_{provider}_data_to_doltgres
    load_result = load_{provider}_data_to_doltgres(rows, schema_metadata, table_name, ddl)

    # STEP 2F: Save session state
    workflow_state.table_name = table_name
    workflow_state.rows_loaded = load_result.get("rows_loaded", 0)
    update_session_from_workflow(session_state, workflow_state)
    SessionStateManager.save(session_state)

    # STEP 2G: Execute SQL query
    sql_message = f"""
    IMPORTANT: Your {Provider} data is loaded in table: {table_name}
    Schema: {json.dumps([c['name'] for c in schema_metadata['columns']])}

    User question: {message}

    Generate SQL to answer this question using the {table_name} table.
    """

    result = await evaluate_with_retry(
        message=sql_message,
        access_token=access_token,
        session_id=session_id,
        dataset=None
    )
    return result.get("response", "Could not generate response.")
```

### Step 6: Add to Sync Manager

File: `agents/new_sql/mcp_sync_manager.py`

The `determine_sync_strategy()` function already handles generic providers. Just pass `provider="{provider}"` and it works. No changes needed unless you have special sync logic (like GA4's 3-day resync).

---

## UPSERT Pattern — CRITICAL RULE

**Always use UPSERT. Never plain INSERT for MCP data.**

```python
# CORRECT — prevents duplicates, never touches created_at
INSERT INTO table (col1, col2, email_id, last_synced_at)
VALUES (%s, %s, %s, NOW())
ON CONFLICT (email_id) DO UPDATE SET
    col1 = EXCLUDED.col1,
    col2 = EXCLUDED.col2,
    last_synced_at = EXCLUDED.last_synced_at
    -- DO NOT include created_at here

# WRONG — will fail on re-sync
INSERT INTO table (col1, col2) VALUES (%s, %s)
```

---

## Sync Strategy Logic — Always Follow This

```python
# In mcp_sync_manager.py — this is the exact decision tree:

if not table_exists:
    return FULL_SYNC          # Table doesn't exist → fetch everything

if row_count == 0:
    return FULL_SYNC          # Table empty → fetch everything

if not last_synced_at:
    return FULL_SYNC          # No timestamp → safety fallback

else:
    return INCREMENTAL_SYNC   # Only fetch since last_synced_at
                              # Gmail: subtract 1 minute overlap
                              # GA4: always re-fetch last 3 days (mutable data)
```

---

## Table Naming Convention

```python
# Gmail
table_name = f"gmail_emails_{safe_session_id}"      # e.g. gmail_emails_2a64f7bb_decc_4c19

# Google Analytics
table_name = f"ga_report_{safe_session_id}"         # e.g. ga_report_537e62d6_b59d_4461

# New provider pattern
safe_session_id = str(session_id).replace("-", "_").replace("@", "_")[:20]
table_name = f"{provider}_{data_type}_{safe_session_id}"
```

---

## Doltgres Compatibility Rules — NEVER BREAK THESE

Doltgres is PostgreSQL-compatible but has limits. Always follow:

| Rule | DO | DO NOT |
|------|----|--------|
| Connections | Use `psycopg2` | Use `psycopg3` / `asyncpg` |
| Port | 5433 | 5432 |
| Vectors | Store in Qdrant | Use `vector(1536)` column in Doltgres |
| Array types | Use `TEXT` (store JSON) | Use `TEXT[]` or `JSONB[]` |
| Full-text index | Use simple `CREATE INDEX` | Use `GIN` / `to_tsvector` |
| Timestamp default | `CURRENT_TIMESTAMP` | `NOW()` (works but be consistent) |
| JSON columns | Use `JSON` type | Use `JSONB` (not fully supported) |
| Conflicts | Two-step: try INSERT, catch error, UPDATE | `ON CONFLICT DO UPDATE` (limited support) |

---

## State Manager — How to Use

```python
from agents.new_sql.state_manager import (
    SessionStateManager,
    create_workflow_state_from_session,
    update_session_from_workflow
)

# Load or create session (Step 2A)
session_state = SessionStateManager.load_or_create(session_id)

# Create workflow state (inherits from session)
workflow_state = create_workflow_state_from_session(
    session_state=session_state,
    user_query=message
)

# ... do your steps ...

# Save back (Step 2F)
workflow_state.table_name = table_name
workflow_state.rows_loaded = 150
update_session_from_workflow(session_state, workflow_state)
SessionStateManager.save(session_state)
```

**SessionState persists these across requests:**
- `table_name` — so next request reuses same table
- `has_initial_sync` — don't re-fetch if already done
- `last_sync_at` — window for incremental sync
- `provider` — which integration (gmail/ga4/slack)

---

## Evaluation Loop — How to Use

```python
from agents.new_sql.evaluation_loop import evaluate_with_retry

result = await evaluate_with_retry(
    message=f"""
    IMPORTANT: Data is in table: {table_name}
    Schema: {schema_info}
    User question: {user_query}
    """,
    access_token=access_token,
    session_id=session_id,
    dataset=None,            # Pass None for MCP queries
    max_attempts=1,          # From env: MAX_EVALUATION_RETRIES
    confidence_threshold=7.0 # From env: JUDGE_CONFIDENCE_THRESHOLD
)

# Result dict:
# result["status"]    → "success" | "partial_success" | "error"
# result["response"]  → full formatted response string
# result["sql_query"] → the SQL that was generated
# result["score"]     → judge score (1-10)
# result["attempts"]  → how many tries needed
```

**Auto-save to KB:** If `score >= 7.0`, evaluation_loop automatically saves to `ai.query_knowledge`.

---

## Deep Analysis — When & How to Trigger

```python
# In orchestrator.py, after loading data, check analysis mode:
intent_result = await classify_intent_async(message)
analysis_mode = intent_result.get("analysis_mode", "NORMAL")

if analysis_mode == "DEEP_ANALYSIS":
    from agents.new_sql.deep_analysis_agent import DeepAnalysisAgent

    agent = DeepAnalysisAgent()
    result = await agent.generate_comprehensive_insights(
        user_query=message,
        table_name=table_name,
        db_url=os.getenv("DB_URL"),
        schema_metadata={
            "table_name": table_name,
            "columns": schema_metadata["columns"]
        }
    )
    return result
else:
    result = await evaluate_with_retry(...)
    return result.get("response")
```

**Deep Analysis triggers on these keywords:**
`"200 insights"`, `"comprehensive"`, `"analyze"`, `"trends"`, `"breakdown"`, `"deep dive"`, `"deep:"` prefix

---

## Environment Variables Reference

```ini
# Database
DB_HOST=localhost
DB_PORT=5433
DB_DATABASE=postgres
DB_USER=postgres
DB_PASS=password
DB_URL=postgresql+psycopg://postgres:password@localhost:5433/postgres

# Models (via OpenRouter)
OPENROUTER_API_KEY=sk-or-v1-...
INTENT_AGENT_MODEL=deepseek/deepseek-chat
JUDGE_AGENT_MODEL=openai/gpt-4o-mini

# Evaluation
JUDGE_CONFIDENCE_THRESHOLD=7.0
MAX_EVALUATION_RETRIES=1
ENABLE_RAG_ENHANCEMENT=true

# Feature flags
ENABLE_NEW_SQL_AGENT=true

# Vector DB
QDRANT_URL=http://13.53.217.206:6333
QDRANT_API_KEY=...

# MCP (ComposeIO)
MCP_SERVER_URL=https://api.openanalyst.com/integrations

# GA4
GA_PROPERTY_ID=521729668    # Local testing only; must come from user query in prod
```

---

## GA4 Specifics — Key Differences

GA4 is the most complex provider. Key rules:

1. **Always fetch ALL metrics/dimensions** (not just what user asked). Get complete data once, SQL filters it.
   - Metrics: `activeUsers, sessions, totalUsers, screenPageViews, conversions, engagementRate, bounceRate, averageSessionDuration, sessionsPerUser, eventCount`
   - Dimensions: `date, sessionSource, sessionMedium, deviceCategory, country, city, browser, operatingSystem`

2. **Always re-fetch last 3 days** on incremental sync (GA4 data is mutable for ~48h after collection)

3. **Property ID priority:**
   - 1st: Extract from user query ("property 123456")
   - 2nd: Session state (if user set it earlier)
   - 3rd: `GA_PROPERTY_ID` env var (local testing only — warn user in production)

4. **Time windows** use GA4 relative format: `"30daysAgo"`, `"today"`, `"7daysAgo"`

---

## Gmail Specifics — Key Rules

1. **UPSERT on `email_id`** — emails never duplicate even if re-fetched
2. **`created_at` is immutable** — never update on UPSERT
3. **1-minute overlap** on incremental sync window (clock skew protection)
4. **Background jobs** created on first sync:
   - `background_backward_sync.py` — fetches older email history
   - `scheduled_forward_sync.py` — polls for new incoming emails

---

## Knowledge Base — Two Separate Systems

| System | Table | Purpose | Auto-saved? |
|--------|-------|---------|------------|
| SQL Query KB | `ai.query_knowledge` | Successful SQL queries for RAG | Yes, if score ≥ 7.0 |
| Integration KB | `gmail_integration_knowledge`, etc. | MCP action patterns with embeddings | Manual via `IntegrationKBManager.save_action()` |

**View SQL Query KB:**
```bash
python view_my_kb.py
```

**Integration KB tables have:**
- `full_result TEXT` — full content (not just summary)
- `qdrant_point_id TEXT` — link to vector in Qdrant
- `result_summary TEXT` — brief preview

---

## Current Active Tables

```
GA4 report tables:  22 (public.ga_report_{session_id})
Session state:       1 (public.session_state)
SQL Query KB:        1 (ai.query_knowledge) — 7 entries
Integration KBs:     4 (gmail/slack/googledocs/ga4_integration_knowledge)
```

---

## Debugging Tips

```bash
# Check what GA tables exist
python -c "
import psycopg2, os; from dotenv import load_dotenv; load_dotenv()
conn = psycopg2.connect(host=os.getenv('DB_HOST'), port=int(os.getenv('DB_PORT')), database=os.getenv('DB_DATABASE'), user=os.getenv('DB_USER'), password=os.getenv('DB_PASS'))
cursor = conn.cursor()
cursor.execute(\"SELECT table_name FROM information_schema.tables WHERE table_name LIKE 'ga_%'\")
for r in cursor.fetchall(): print(r[0])
"

# View saved KB queries
python view_my_kb.py

# Check session states
python -c "
import psycopg2, os; from dotenv import load_dotenv; load_dotenv()
conn = psycopg2.connect(host=os.getenv('DB_HOST'), port=int(os.getenv('DB_PORT')), database=os.getenv('DB_DATABASE'), user=os.getenv('DB_USER'), password=os.getenv('DB_PASS'))
cursor = conn.cursor()
cursor.execute('SELECT session_id[:20], provider, table_name, last_sync_at FROM session_state ORDER BY updated_at DESC LIMIT 5')
for r in cursor.fetchall(): print(r)
"

# Start the server
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

---

## Full Reference: See NEW_SQL_AGENT_COMPLETE_GUIDE.md

For complete flowcharts, deep analysis details, and every step explained visually, see:
`NEW_SQL_AGENT_COMPLETE_GUIDE.md` in this root folder.
