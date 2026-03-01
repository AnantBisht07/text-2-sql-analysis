# New SQL Agent — Complete System Guide

> **Last Updated:** 2026-02-17
> **Status:** Production Ready
> **All 3 Phases:** INJECTION + OUTPUT + MCP_QUERY fully operational

---

## Table of Contents

1. [System Overview](#system-overview)
2. [High-Level Architecture Flowchart](#high-level-architecture-flowchart)
3. [Phase 1: INJECTION Flow (CSV Upload)](#phase-1-injection-flow)
4. [Phase 2: OUTPUT Flow (Database Query)](#phase-2-output-flow)
5. [Phase 3: MCP_QUERY Flow (Live External Data)](#phase-3-mcp_query-flow)
6. [Deep Analysis System (3-Phase)](#deep-analysis-system)
7. [Knowledge Base (KB) — Auto-Save & RAG](#knowledge-base-system)
8. [Evaluation Loop (Judge Agent)](#evaluation-loop)
9. [State Management & Incremental Sync](#state-management)
10. [All Components Map](#all-components-map)
11. [Current Status & Stats](#current-status--stats)

---

## System Overview

The New SQL Agent is a **multi-agent orchestration system** that converts natural language to SQL, queries external data sources, and generates deep analytics insights.

### Core Capabilities

| Capability | Description |
|-----------|-------------|
| **Intent Detection** | Classifies query type (CSV upload / DB query / Live data) |
| **SQL Generation** | Generates SQL with RAG-enhanced context from past queries |
| **Judge Evaluation** | Scores SQL quality (1-10), rejects if below 7.0 |
| **Auto-Retry Refinement** | Uses judge feedback to improve failed queries |
| **Deep Analysis** | 50+ template + 10 custom queries → 200+ insights |
| **Incremental Sync** | Gmail/GA4 data sync with UPSERT, tracks last_synced_at |
| **Knowledge Base** | Auto-saves successful queries for future RAG enhancement |
| **Session Memory** | Persistent state across multiple requests |

### Entry Point

Every request enters through one single function:

```
POST /api/v1/chat
    ↓
api/v1/chat.py
    ↓ (if ENABLE_NEW_SQL_AGENT=true)
agents/new_sql/orchestrator.py → new_sql_orchestrator()
```

---

## High-Level Architecture Flowchart

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         USER SENDS A MESSAGE                                │
└──────────────────────────────────┬──────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    STEP 1: INTENT CLASSIFICATION                            │
│                                                                             │
│   intent_agent.py  ─────────────────────────────────────────────────────   │
│                                                                             │
│   Input: user message                                                       │
│   Model: deepseek/deepseek-chat (via OpenRouter)                            │
│   Output: { type, analysis_mode, entities }                                 │
│                                                                             │
│   type ──────────────────────────────────────────────────────────────────  │
│     │                                                                        │
│     ├── "INJECTION"    → Upload CSV / Excel / Data file                    │
│     ├── "OUTPUT"       → Query existing database                            │
│     └── "MCP_QUERY"   → External data (Gmail, GA4, BigQuery)              │
│                                                                             │
│   analysis_mode ────────────────────────────────────────────────────────── │
│     ├── "NORMAL"       → Standard single SQL query                         │
│     └── "DEEP_ANALYSIS" → 3-phase analysis → 200+ insights                │
└──────────────────────────────────┬──────────────────────────────────────────┘
                                   │
               ┌───────────────────┼───────────────────┐
               │                   │                   │
               ▼                   ▼                   ▼
        ┌──────────┐      ┌─────────────┐      ┌──────────────┐
        │INJECTION │      │   OUTPUT    │      │  MCP_QUERY   │
        │  FLOW    │      │   FLOW      │      │    FLOW      │
        └──────────┘      └─────────────┘      └──────────────┘
             │                  │                     │
    [See Phase 1]      [See Phase 2]         ┌────────┴─────────┐
                                             │                  │
                                             ▼                  ▼
                                       ┌─────────┐       ┌──────────┐
                                       │  Gmail  │       │  Google  │
                                       │  Flow   │       │Analytics │
                                       └─────────┘       └──────────┘
```

---

## Phase 1: INJECTION Flow

> **Trigger:** User uploads a CSV file or says "load this data"

### Step-by-Step

```
CSV FILE UPLOADED
       │
       ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP A: INTENT = INJECTION detected                                  │
│   intent_agent → type = "INJECTION"                                  │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP B: SCHEMA INFERENCE                                             │
│   schema_agent.infer_schema_from_csv()                               │
│                                                                       │
│   ┌─ Read CSV with pandas                                            │
│   ├─ Infer SQL types per column:                                     │
│   │   int64     → INTEGER                                            │
│   │   float64   → NUMERIC                                            │
│   │   bool      → BOOLEAN                                            │
│   │   datetime  → TIMESTAMP                                          │
│   │   object    → Smart detection:                                   │
│   │               yes/no/true/false → BOOLEAN                        │
│   │               numeric strings  → NUMERIC                         │
│   │               date strings     → TIMESTAMP                       │
│   │               default          → VARCHAR(50-1000)                │
│   ├─ Normalize column names (lowercase, underscores, no special chars)│
│   └─ Generate table_name from filename                               │
│                                                                       │
│   Output: { ddl, schema_metadata, columns[] }                        │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP C: CREATE TABLE DDL                                             │
│   schema_agent.generate_create_table_ddl()                           │
│                                                                       │
│   CREATE TABLE IF NOT EXISTS public.{table_name} (                   │
│       id SERIAL PRIMARY KEY,                                         │
│       {col1} {type1},                                                │
│       {col2} {type2},                                                │
│       ...                                                             │
│   )                                                                  │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP D: DATA LOADING                                                 │
│   schema_agent.process_csv_upload()                                  │
│                                                                       │
│   ─ Execute DDL to create table                                      │
│   ─ Insert all rows with psycopg2                                    │
│   ─ Commit transaction                                               │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP E: DATASET REGISTRATION                                         │
│   datasets/registry.py                                               │
│                                                                       │
│   ─ Register table in dataset registry                               │
│   ─ Makes table available for OUTPUT queries                         │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
        ✅ "Your data has been loaded! You can now ask questions."
```

---

## Phase 2: OUTPUT Flow

> **Trigger:** User queries existing database (e.g. "show top 10 customers")

### Step-by-Step

```
USER QUERY: "show me top 10 products by revenue"
       │
       ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP A: INTENT = OUTPUT detected                                     │
│   intent_agent → type = "OUTPUT"                                     │
│                  analysis_mode = "NORMAL" or "DEEP_ANALYSIS"         │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP B: DATASET ROUTING                                              │
│   orchestrator → find active dataset                                 │
│                                                                       │
│   ─ Check if dataset specified in query                              │
│   ─ Use session's last active dataset                                │
│   ─ Fall back to default dataset                                     │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP C: CHECK ANALYSIS MODE                                          │
│                                                                       │
│   NORMAL?  ──────────────────────────────────────► EVALUATION LOOP  │
│                                                       (see below)    │
│                                                                       │
│   DEEP_ANALYSIS?  ───────────────────────────────► DEEP ANALYSIS    │
│                                                       (see Phase 6)  │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ (NORMAL path)
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP D: EVALUATION LOOP (evaluation_loop.py)                        │
│   (Full detail in Section 8)                                         │
│                                                                       │
│   Attempt 1:                                                         │
│     ├─ RAG: Search KB for similar queries                            │
│     ├─ SQL Agent: Generate SQL with RAG context                      │
│     ├─ Execute SQL on database                                       │
│     └─ Judge Agent: Score (1-10)                                     │
│           ≥ 7.0? → Accept ✅ → Save to KB → Return response         │
│           < 7.0? → Retry with feedback                               │
│                                                                       │
│   Attempt 2+ (up to MAX_EVALUATION_RETRIES=1):                      │
│     ├─ Query Refiner: Build better prompt using feedback             │
│     ├─ SQL Agent: Regenerate SQL                                     │
│     ├─ Execute SQL                                                   │
│     └─ Judge: Score again                                            │
│           ≥ 7.0? → Accept ✅ → Save to KB                           │
│           All failed? → Return best result                           │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
        ✅ Formatted response with SQL results + evaluation metadata
```

---

## Phase 3: MCP_QUERY Flow

> **Trigger:** User asks for live external data (Gmail, Google Analytics 4)

### 3A: Google Analytics 4 Flow

```
USER: "analyze my website traffic for last 30 days"
       │
       ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2A: LOAD SESSION STATE                                          │
│   state_manager.SessionStateManager.load_or_create(session_id)      │
│                                                                       │
│   ─ Looks up session in DB (public.session_state table)             │
│   ─ Finds existing table_name if already synced                      │
│   ─ Creates new session if first time                                │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2B: DETERMINE SYNC STRATEGY                                     │
│   mcp_sync_manager.determine_sync_strategy()                         │
│                                                                       │
│   Does table exist in Doltgres?                                      │
│     NO  → FULL_SYNC (fetch all 90 days of data)                     │
│     YES → Does it have rows?                                         │
│             NO  → FULL_SYNC                                           │
│             YES → Does it have last_synced_at?                       │
│                     NO  → FULL_SYNC (safety fallback)                │
│                     YES → INCREMENTAL_SYNC (fetch only new data)     │
│                           + always re-fetch last 3 days              │
│                           (GA4 data is mutable for ~48h)             │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2C: FETCH GA4 DATA                                              │
│   ga_data_fetcher.fetch_ga_reports_via_mcp()                         │
│                                                                       │
│   ALWAYS fetches all 18 dimensions/metrics (comprehensive approach):  │
│                                                                       │
│   Metrics (10):                                                      │
│     activeUsers, sessions, totalUsers, screenPageViews,             │
│     conversions, engagementRate, bounceRate,                         │
│     averageSessionDuration, sessionsPerUser, eventCount              │
│                                                                       │
│   Dimensions (8):                                                    │
│     date, sessionSource, sessionMedium, deviceCategory,             │
│     country, city, browser, operatingSystem                          │
│                                                                       │
│   ─ Time window: last 90 days (full) or 3-day resync (incremental)  │
│   ─ Max rows: 10,000                                                  │
│   ─ Property ID: from user query → session → .env                   │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2D: SCHEMA INFERENCE FROM GA DATA                               │
│   ga_schema_agent.infer_schema_from_ga_data()                        │
│                                                                       │
│   ─ Analyze actual GA row structure                                  │
│   ─ Map GA metric types to SQL types                                 │
│   ─ Generate CREATE TABLE DDL                                        │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2E: LOAD DATA TO DOLTGRES                                       │
│   ga_data_loader.load_ga_data_to_doltgres()                          │
│                                                                       │
│   FULL_SYNC:                                                         │
│   ─ Create table from DDL                                            │
│   ─ INSERT all rows                                                  │
│   ─ Set last_synced_at = NOW()                                       │
│                                                                       │
│   INCREMENTAL_SYNC:                                                  │
│   ─ DELETE rows for last 3 days (resync window)                      │
│   ─ INSERT fresh rows for those 3 days                               │
│   ─ INSERT new rows for dates after last sync                        │
│   ─ Update last_synced_at = NOW()                                    │
│                                                                       │
│   Table naming: ga_report_{session_id[:20]}                          │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2F: SAVE SESSION STATE                                          │
│   state_manager.update_session_from_workflow()                       │
│                                                                       │
│   ─ Save table_name to session (persists for next request)           │
│   ─ Save last_sync_at timestamp                                      │
│   ─ Mark has_initial_sync = True                                     │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2G: EXECUTE SQL QUERY                                           │
│   evaluation_loop.evaluate_with_retry()                              │
│                                                                       │
│   ─ Message to SQL agent includes: table name, schema, user query   │
│   ─ Full evaluation loop with RAG + Judge + KB save                 │
│   ─ OR → DEEP_ANALYSIS mode if triggered                             │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
        ✅ Analytics results with trends, breakdowns, insights
```

### 3B: Gmail Flow

```
USER: "show me my last 10 emails from Bob"
       │
       ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2A: LOAD SESSION STATE                                          │
│   ─ Check for existing gmail_emails_{session_id} table              │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2B: DETERMINE SYNC STRATEGY                                     │
│   mcp_sync_manager.determine_sync_strategy()                         │
│                                                                       │
│   FULL_SYNC (first time):                                            │
│   ─ Fetch last 3 months of emails                                    │
│   ─ Query format: after:YYYY/MM/DD                                   │
│                                                                       │
│   INCREMENTAL_SYNC (has table):                                      │
│   ─ Fetch only since last_synced_at                                  │
│   ─ 1-minute overlap to avoid missing emails (clock skew)           │
│   ─ Query format: after:YYYY/MM/DD                                   │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2C: FETCH EMAILS VIA MCP                                        │
│   mcp_data_fetcher.fetch_emails_via_mcp()                            │
│                                                                       │
│   ─ Calls ComposeIO MCP server                                       │
│   ─ Returns: subject, sender, date, body, labels, email_id          │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2D: UPSERT TO DOLTGRES                                          │
│   mcp_data_loader.load_emails_to_doltgres() with UPSERT             │
│                                                                       │
│   INSERT INTO gmail_emails_{session_id} (...) VALUES (...)          │
│   ON CONFLICT (email_id) DO UPDATE SET                               │
│       subject = EXCLUDED.subject,                                    │
│       ...                                                             │
│       last_synced_at = EXCLUDED.last_synced_at                       │
│       -- NOTE: created_at is NEVER updated (preserves original)      │
│                                                                       │
│   ─ Prevents duplicate emails                                        │
│   ─ Updates existing if re-fetched                                   │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2E: BACKGROUND SYNC JOBS (first time only)                      │
│                                                                       │
│   Backward Job: Fetch emails BEFORE initial date (older history)    │
│   Forward Job:  Watch for NEW emails (continuous polling)            │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2F: EXECUTE SQL                                                 │
│   ─ Full evaluation loop                                             │
│   ─ SQL queries against gmail_emails_{session_id} table             │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
        ✅ "Here are your 10 latest emails from Bob: ..."
```

---

## Deep Analysis System

> **Trigger:** `analysis_mode = "DEEP_ANALYSIS"` from Intent Agent
> **Trigger Keywords:** "200 insights", "comprehensive analysis", "deep dive", "analyze trends", "full breakdown", "deep:"

### Detection Logic

```
User message analyzed by Intent Agent:
   ─ Explicit: user says "deep analysis" or "200 insights"
   ─ Keywords: analyze, comprehensive, trends, breakdown, deep dive
   ─ Heuristics: numbers ≥50, multiple dimensions requested
   ─ Default: NORMAL (unless above triggers)
```

### 3-Phase Deep Analysis Flowchart

```
USER: "give me 200 insights about my GA4 data"
       │
       ▼
┌─────────────────────────────────────────────────────────────────────┐
│          DEEP ANALYSIS AGENT: generate_comprehensive_insights()      │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌═════════════════════════════════════════════════════════════════════┐
║  PHASE 1: TEMPLATE QUERIES (50+ queries)                           ║
╠═════════════════════════════════════════════════════════════════════╣
║                                                                      ║
║  _extract_dimensions()                                               ║
║  ─ Identify temporal columns (date, week, month, year)              ║
║  ─ Identify geographic cols (country, city, region)                 ║
║  ─ Identify categorical cols (device, browser, source, medium)      ║
║                                                                      ║
║  _generate_dimension_queries()                                       ║
║  ─ Single-dimension: GROUP BY each col with all metrics             ║
║     "SELECT country, SUM(sessions), AVG(bounceRate) FROM ..."      ║
║  ─ Cross-dimensional: 2-column combinations                         ║
║     "SELECT country, deviceCategory, SUM(sessions) FROM ..."       ║
║  ─ Time-series: Daily/weekly trends                                 ║
║     "SELECT date, SUM(sessions) FROM ... ORDER BY date"            ║
║  ─ Top/Bottom: Rank by each metric                                  ║
║     "SELECT country FROM ... ORDER BY sessions DESC LIMIT 10"       ║
║  ─ Distribution: MIN, MAX, AVG, PERCENTILE for each metric         ║
║     "SELECT MIN(sessions), MAX(sessions), AVG(sessions) FROM ..."  ║
║                                                                      ║
║  _execute_queries_parallel()                                         ║
║  ─ ALL queries execute in parallel (asyncio.gather)                 ║
║  ─ Direct psycopg3 connection (no evaluation loop)                  ║
║  ─ Failed queries skipped (non-blocking)                            ║
║                                                                      ║
║  Result: List of {dimension, rows, data} dicts                      ║
╚══════════════════════════════╤══════════════════════════════════════╝
                               │
                               ▼
┌═════════════════════════════════════════════════════════════════════┐
║  PHASE 2: CUSTOM CREATIVE QUERIES (10 queries)                     ║
╠═════════════════════════════════════════════════════════════════════╣
║                                                                      ║
║  _generate_custom_queries()                                          ║
║  ─ LLM (Claude Sonnet) analyzes Phase 1 results                    ║
║  ─ Identifies patterns, anomalies, hidden correlations              ║
║  ─ Generates 10 advanced SQL queries:                               ║
║     ├─ Window functions (LAG, LEAD, ROW_NUMBER, PERCENT_RANK)      ║
║     ├─ Cohort analysis                                              ║
║     ├─ Trend detection (week-over-week, MoM)                       ║
║     ├─ Correlation analysis (device × source × engagement)         ║
║     ├─ Outlier investigation                                        ║
║     ├─ Funnel analysis                                              ║
║     └─ Segmentation queries                                         ║
║                                                                      ║
║  JUDGE VALIDATION for each custom query:                            ║
║  ─ judge_agent.evaluate_query() called                              ║
║  ─ Score must be ≥ 7/10 to execute                                  ║
║  ─ Failed queries (< 7) are SKIPPED                                 ║
║  ─ Only validated queries run against database                      ║
║                                                                      ║
║  Result: List of high-quality analytical results                    ║
╚══════════════════════════════╤══════════════════════════════════════╝
                               │
                               ▼
┌═════════════════════════════════════════════════════════════════════┐
║  PHASE 3: META-ANALYSIS + SYNTHESIS (200+ insights)               ║
╠═════════════════════════════════════════════════════════════════════╣
║                                                                      ║
║  _synthesize_insights_with_llm()                                     ║
║  ─ All Phase 1 + Phase 2 results fed to Claude Sonnet              ║
║  ─ Forced JSON output with exact insight count                      ║
║  ─ Dynamic prompt adapts to: data richness + user request           ║
║                                                                      ║
║  META-ANALYSIS section includes:                                     ║
║  ┌──────────────────────────────────────────────────────────────┐   ║
║  │ Strategic Meta-Analysis                                       │   ║
║  │                                                               │   ║
║  │ Query Coverage:   "50 template + 8 custom queries analyzed"  │   ║
║  │                                                               │   ║
║  │ Data Strengths:   [OK] Rich geographic data                  │   ║
║  │                   [OK] 90-day date range                      │   ║
║  │                                                               │   ║
║  │ Data Weaknesses:  [WARN] No conversion data                  │   ║
║  │                   [WARN] Limited mobile data                  │   ║
║  │                                                               │   ║
║  │ Critical Findings:[CRITICAL] Traffic declining 18%           │   ║
║  │                   [CRITICAL] Mobile bounce rate 72%          │   ║
║  │                                                               │   ║
║  │ What's Working:   [OK] Desktop UX → 72% engagement           │   ║
║  │                   [OK] Organic search growing                 │   ║
║  │                                                               │   ║
║  │ Needs Attention:  [ALERT] Mobile engagement 35% lower        │   ║
║  │                   [ALERT] Weekend traffic drop                │   ║
║  │                                                               │   ║
║  │ Immediate Actions (This Week):                                │   ║
║  │   1. Investigate organic decline                              │   ║
║  │   2. Fix mobile UX issues                                     │   ║
║  │   3. Review bounce rate causes                                │   ║
║  │                                                               │   ║
║  │ Strategic Opportunities (Next Quarter):                       │   ║
║  │   1. Content calendar optimization                            │   ║
║  │   2. Mobile-first redesign                                    │   ║
║  │   3. Paid channel diversification                             │   ║
║  └──────────────────────────────────────────────────────────────┘   ║
║                                                                      ║
║  INSIGHTS section (200+ numbered):                                  ║
║  ┌──────────────────────────────────────────────────────────────┐   ║
║  │ ## Detailed Insights (Total: 200)                            │   ║
║  │                                                               │   ║
║  │ Insight #1: United States accounts for 45% of sessions...   │   ║
║  │ Insight #2: Desktop users have 2.4× higher engagement...    │   ║
║  │ ...                                                           │   ║
║  │ Insight #200: Tuesday sessions spike 40% vs Sunday...       │   ║
║  └──────────────────────────────────────────────────────────────┘   ║
╚══════════════════════════════╤══════════════════════════════════════╝
                               │
                               ▼
        ✅ Comprehensive Report (1,500+ lines markdown):
           - Strategic Meta-Analysis
           - Executive Summary
           - 200+ Data-Driven Insights
           - Key Patterns
           - Actionable Recommendations
```

### Deep Analysis Output Quality

| Metric | Value |
|--------|-------|
| Template queries | 50+ |
| Custom queries (LLM) | 10 (only ≥7/10 execute) |
| Minimum insights | 100 |
| Target insights | 200 |
| Analysis coverage | 80% prescriptive |
| Response size | ~1,500 lines markdown |

---

## Knowledge Base System

### Auto-Save: How It Works

```
QUERY EXECUTION COMPLETES
       │
       ▼
┌─────────────────────────────────────────────────────────────────────┐
│   Judge Agent scores the result                                      │
│                                                                       │
│   Score ≥ 7.0?                                                       │
│     YES → save_query_to_kb() ─────────────────────────────────────► │
│     NO  → skip (do not save low quality queries)                     │
└─────────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│   ai.query_knowledge table (Doltgres)                                │
│                                                                       │
│   Columns saved:                                                     │
│   ─ user_query         ← original question                           │
│   ─ generated_sql      ← SQL that worked                             │
│   ─ result_summary     ← first 500 chars of response                 │
│   ─ confidence_score   ← judge score (7.0-10.0)                      │
│   ─ success = true                                                   │
│   ─ attempt_count      ← how many tries needed                       │
│   ─ user_id, session_id                                              │
│   ─ metadata → { evaluation feedback, issues, dataset }             │
└─────────────────────────────────────────────────────────────────────┘
```

### RAG Enhancement: How It Improves Future Queries

```
NEW QUERY ARRIVES
       │
       ▼
┌─────────────────────────────────────────────────────────────────────┐
│   rag_enhancer.enhance_query_with_rag(user_query)                    │
│                                                                       │
│   1. Search KB for similar queries                                   │
│      ─ LIKE search on user_query (case-insensitive)                  │
│      ─ Filter: success = true, order by confidence DESC              │
│      ─ Returns: top 5 similar examples                               │
│                                                                       │
│   2. Extract patterns from results                                   │
│      ─ Which tables were used?                                       │
│      ─ Were JOINs used?                                              │
│      ─ Were aggregations (SUM, COUNT) used?                          │
│      ─ High confidence examples (≥ 8.0)                              │
│                                                                       │
│   3. Build enhanced prompt:                                          │
│      "[RAG Context - Similar Past Queries]                           │
│       Query 1: Show top 10 products...                               │
│       SQL: SELECT product_name, SUM(revenue)...                      │
│       Score: 8.5/10                                                  │
│                                                                       │
│       User Query: {original_query}"                                  │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
        ✅ SQL Agent uses past successes as reference
           = Higher first-attempt accuracy
           = Fewer retries needed
```

### Current KB Stats (as of 2026-02-17)

```
Total Saved Queries: 7
Successful: 7 (100%)
Average Score: 7.3/10
All queries: Google Analytics related

KB is growing! Every ≥7.0 query auto-saved.
```

### View Your KB Anytime

```bash
python view_my_kb.py
```

---

## Evaluation Loop

> Core quality gate for all SQL queries

### Full Flow

```
evaluate_with_retry(message, access_token, session_id, dataset,
                    max_attempts=1, confidence_threshold=7.0)
       │
       ▼
┌─────────────────────────────────────────────────────────────────────┐
│   ATTEMPT 1                                                          │
│                                                                       │
│   1a. RAG ENHANCEMENT (first attempt only)                          │
│       ─ Search KB for similar successful queries                    │
│       ─ Build enhanced prompt: [RAG context] + user query           │
│       ─ Skip if ENABLE_RAG_ENHANCEMENT=false or no results          │
│                                                                       │
│   1b. SQL AGENT                                                      │
│       ─ Send enhanced message to SQL Agent                           │
│       ─ Agent generates SQL + runs it + returns results             │
│       ─ Extract SQL from response (markdown or raw)                  │
│                                                                       │
│   1c. JUDGE EVALUATION (judge_agent.py)                             │
│       ─ Judge sees: user query + generated SQL + results            │
│       ─ Scores on: accuracy, completeness, correctness, clarity     │
│       ─ Returns: { score, accept, feedback, issues, suggestions }   │
│                                                                       │
│   1d. DECISION                                                       │
│       score ≥ 7.0 OR accept = True?                                 │
│         YES → Save to KB → Return response ✅                       │
│         NO  → Continue to Attempt 2                                  │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ (if score < 7.0)
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│   ATTEMPT 2+ (max_attempts=1 means only 1 retry = 2 total)          │
│                                                                       │
│   2a. QUERY REFINEMENT (query_refiner.py)                           │
│       ─ Analyze judge feedback → categorize issue:                  │
│         SYNTAX / INTENT / QUALITY / COMPLETENESS                     │
│       ─ Search KB for successful similar queries                    │
│       ─ Build refined prompt with:                                   │
│         • Original request                                           │
│         • Previous failed SQL                                        │
│         • Judge's feedback                                           │
│         • Issue category + suggestions                               │
│         • 2 KB examples (with SQL code blocks)                      │
│         • Category-specific improvement guidance                    │
│                                                                       │
│   2b. SQL AGENT (with refined prompt)                               │
│   2c. JUDGE EVALUATION again                                        │
│   2d. DECISION: accept → KB save, OR return best result            │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│   RETURN (all attempts used)                                         │
│   ─ Best result so far (highest score)                              │
│   ─ status = "success" or "partial_success" or "error"              │
│   ─ Includes: response, sql_query, score, attempts, history         │
└─────────────────────────────────────────────────────────────────────┘
```

### Judge Scoring Criteria

| Score | Meaning | Action |
|-------|---------|--------|
| 1-4 | Very poor (wrong table, syntax error) | Always retry |
| 5-6 | Below threshold (incomplete, low quality) | Retry |
| **7-8** | **Acceptable (correct, mostly complete)** | **Accept + Save to KB** |
| 9-10 | Excellent (perfect match, well formatted) | Accept + Save to KB |

### Thresholds (from .env)

```ini
JUDGE_CONFIDENCE_THRESHOLD=7.0   # Minimum score to accept
MAX_EVALUATION_RETRIES=1          # Total retries (= 2 attempts max)
JUDGE_AGENT_MODEL=openai/gpt-4o-mini
```

---

## State Management

> Persistent memory across requests

### Two-Level State System

```
┌─────────────────────────────────────────────────────────────────────┐
│   SESSION STATE (persistent, DB-backed)                              │
│   Table: public.session_state                                        │
│                                                                       │
│   ─ session_id           Unique session identifier                  │
│   ─ provider             gmail / google_analytics / etc.            │
│   ─ table_name           Where data was loaded (reused next time!)  │
│   ─ has_initial_sync     Don't refetch if already synced            │
│   ─ last_sync_at         For incremental sync window                │
│   ─ total_emails         Cumulative count                            │
│   ─ backward_job_id      Background job: older history              │
│   ─ forward_job_id       Background job: new incoming               │
│   ─ created_at / updated_at                                          │
└─────────────────────────────────────────────────────────────────────┘
                               +
┌─────────────────────────────────────────────────────────────────────┐
│   WORKFLOW STATE (per-request, in-memory)                            │
│                                                                       │
│   ─ user_query           Current request                            │
│   ─ raw_messages         Fetched data                               │
│   ─ schema_metadata      Inferred schema                            │
│   ─ sync_strategy        FULL or INCREMENTAL                        │
│   ─ rows_loaded          How many rows inserted                     │
│   ─ route_decision       Which pipeline was used                    │
│   ─ errors / warnings    Tracking issues                            │
└─────────────────────────────────────────────────────────────────────┘
```

### Incremental Sync Rules

```
GMAIL:
  Full sync   → last 3 months  → query: "after:YYYY/MM/DD"
  Incremental → since last_sync_at (- 1 minute overlap)
  UPSERT      → ON CONFLICT (email_id) DO UPDATE

GA4:
  Full sync   → last 90 days
  Incremental → new data + re-fetch last 3 days (mutable window)
  DELETE+INSERT for resync window, INSERT for new data
```

---

## All Components Map

```
text-2-sql_openanalyst-main/
│
├── main.py                          # FastAPI app, middleware setup
├── api/v1/chat.py                   # POST /api/v1/chat endpoint
│
├── agents/new_sql/
│   ├── orchestrator.py              ← MAIN BRAIN: routes all queries
│   ├── intent_agent.py              ← CLASSIFIER: INJECTION/OUTPUT/MCP
│   ├── evaluation_loop.py           ← QUALITY GATE: RAG + Judge + Retry
│   ├── judge_agent.py               ← SCORER: 1-10 quality assessment
│   ├── query_refiner.py             ← IMPROVER: feedback-driven refinement
│   ├── rag_enhancer.py              ← RETRIEVER: past query context
│   ├── kb_manager.py                ← MEMORY: save/search SQL query KB
│   ├── deep_analysis_agent.py       ← ANALYST: 3-phase deep insights
│   ├── schema_agent.py              ← SCHEMA: CSV type inference + DDL
│   ├── state_manager.py             ← STATE: session persistence
│   ├── mcp_sync_manager.py          ← SYNC: full vs incremental strategy
│   ├── ga_data_fetcher.py           ← GA4: fetch from Google Analytics API
│   ├── ga_schema_agent.py           ← GA4: schema from GA rows
│   ├── ga_data_loader.py            ← GA4: load to Doltgres
│   ├── mcp_data_fetcher.py          ← GMAIL: fetch via ComposeIO MCP
│   ├── mcp_data_loader.py           ← GMAIL: UPSERT to Doltgres
│   └── bigquery_data_fetcher.py     ← BQ: BigQuery data fetch
│
├── integrations/
│   ├── kb_manager.py                ← Integration KB (Gmail/GA4/Slack)
│   ├── create_kb_tables_doltgres.sql← Integration KB table DDL
│   └── registry.py                  ← Integration config registry
│
├── core/
│   ├── hybrid_db_client.py          ← Doltgres + Qdrant hybrid client
│   └── hybrid_knowledge.py          ← Agno Knowledge wrapper
│
├── datasets/
│   └── registry.py                  ← Available SQL datasets
│
└── view_my_kb.py                    ← View saved queries anytime
```

---

## Current Status & Stats

### System Status

| Component | Status | Notes |
|-----------|--------|-------|
| Intent Agent | ✅ Active | DeepSeek via OpenRouter |
| SQL Evaluation Loop | ✅ Active | threshold=7.0, retries=1 |
| Judge Agent | ✅ Active | GPT-4o-mini |
| RAG Enhancement | ✅ Active | ENABLE_RAG_ENHANCEMENT=true |
| Knowledge Base | ✅ Active | 7 queries saved |
| GA4 Integration | ✅ Active | 22 tables in DB |
| Deep Analysis | ✅ Active | 3-phase pipeline |
| Session State | ✅ Active | Persistent across requests |
| Gmail Sync | ✅ Active | Incremental UPSERT |
| Qdrant | ✅ Active | http://13.53.217.206:6333 |
| Doltgres | ✅ Active | localhost:5433 |

### Knowledge Base Stats (ai.query_knowledge)

```
Total Saved:    7 queries
Success Rate:   100%
Avg Score:      7.3/10
Dataset:        All Google Analytics (GA4)
Oldest:         2026-02-12
Newest:         2026-02-16
```

### Database Tables

```
GA Report Tables:  22 (one per session/sync)
Session State:      1 table (session_state)
SQL Query KB:       1 table (ai.query_knowledge)
Integration KBs:    4 tables (gmail/slack/googledocs/ga4)
```

### Query Flow Summary

```
Every user message:
  1. Intent classified (deepseek, ~200ms)
  2. Routed to flow (instant)
  3. RAG context fetched (psycopg2, ~50ms)
  4. SQL generated + executed (SQL agent, ~2-5s)
  5. Judge scores result (~1s)
  6. If ≥7.0 → saved to KB (async, non-blocking)
  7. Response returned to user

For Deep Analysis:
  1-2.  Same as above
  3.    50+ template queries (parallel, ~5-10s)
  4.    10 custom queries (LLM + judge, ~10-15s)
  5.    200+ insights synthesized (claude-sonnet, ~20-30s)
  6.    Full report returned (~1,500 lines markdown)

Total for Deep Analysis: ~45-60 seconds
```

---

## Quick Commands

```bash
# View saved queries in KB
python view_my_kb.py

# Check GA4 tables in database
python -c "
import psycopg2, os
from dotenv import load_dotenv
load_dotenv()
conn = psycopg2.connect(host=os.getenv('DB_HOST'), port=int(os.getenv('DB_PORT')), database=os.getenv('DB_DATABASE'), user=os.getenv('DB_USER'), password=os.getenv('DB_PASS'))
cursor = conn.cursor()
cursor.execute(\"SELECT table_name FROM information_schema.tables WHERE table_name LIKE 'ga_report_%'\")
for r in cursor.fetchall(): print(r[0])
"

# Check session states
python -c "
import psycopg2, os
from dotenv import load_dotenv
load_dotenv()
conn = psycopg2.connect(host=os.getenv('DB_HOST'), port=int(os.getenv('DB_PORT')), database=os.getenv('DB_DATABASE'), user=os.getenv('DB_USER'), password=os.getenv('DB_PASS'))
cursor = conn.cursor()
cursor.execute('SELECT session_id, provider, table_name, last_sync_at, has_initial_sync FROM session_state')
for r in cursor.fetchall(): print(r)
"

# Start the server
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

---

*This document reflects the complete system as of 2026-02-17.*
*All three phases (INJECTION, OUTPUT, MCP_QUERY) are fully operational.*
*Deep Analysis 3-phase pipeline: COMPLETE.*
*KB auto-save: ACTIVE (7 queries saved).*
*Incremental sync (Gmail + GA4): ACTIVE.*
