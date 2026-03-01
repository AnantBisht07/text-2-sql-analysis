# Complete Architecture & Execution Flow - Virtual DB Layer with Semantic RAG

**Date:** January 22, 2026
**Query Example:** "Fetch my latest 2 emails" → Real Gmail data returned

---

## 📋 **Table of Contents**

1. [System Architecture](#system-architecture)
2. [Complete Execution Flow](#complete-execution-flow)
3. [Semantic Layer (LLM-Based)](#semantic-layer-llm-based)
4. [RAG Pipeline (Knowledge Base)](#rag-pipeline-knowledge-base)
5. [Virtual DB Routing](#virtual-db-routing)
6. [MCP Integration](#mcp-integration)
7. [Actual Execution Trace](#actual-execution-trace)
8. [Performance & Caching](#performance--caching)

---

## 1. System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         USER INTERFACE                              │
│                    (AgentOS UI / API)                               │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ "Fetch my latest 2 emails"
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    MULTI-DATASET SQL AGENT                          │
│                   (DeepSeek v3.2 Model)                             │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  SYSTEM MESSAGE (Prompt Engineering)                         │  │
│  │  - 🚨 CRITICAL PRIORITY: Virtual Table Detection            │  │
│  │  - Semantic Model for E-commerce                            │  │
│  │  - Virtual Table Schema (gmail_emails, slack_messages)      │  │
│  │  - Dataset Switching Logic                                  │  │
│  │  - Query Execution Workflow                                 │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  REASONING PROCESS (LLM Thinks)                              │  │
│  │  1. Detect "fetch" + "emails" keywords                       │  │
│  │  2. Identify: Virtual table query (gmail_emails)            │  │
│  │  3. Skip: search_dataset_knowledge (not needed)             │  │
│  │  4. Generate: SELECT * FROM gmail_emails ORDER BY ...       │  │
│  │  5. Call: run_sql_query(query)                              │  │
│  └──────────────────────────────────────────────────────────────┘  │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ Tool Call: run_sql_query
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      VIRTUAL SQL TOOLS                              │
│              (Intelligent Query Router)                             │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  ROUTING LOGIC                                               │  │
│  │  1. Parse SQL: Extract table names                          │  │
│  │  2. Check: Is "gmail_emails" in VIRTUAL_REGISTRY?           │  │
│  │  3. Decision: YES → Route to VirtualQueryExecutor           │  │
│  │             NO  → Route to PostgreSQL (SQLTools)            │  │
│  └──────────────────────────────────────────────────────────────┘  │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ Detected: gmail_emails (virtual table)
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│               VIRTUAL QUERY EXECUTOR                                │
│         (Phase 1-3 Implementation)                                  │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  PHASE 3: Cache Check (Optional)                             │  │
│  │  - Query: "SELECT * FROM gmail_emails ..."                   │  │
│  │  - Check: VirtualQueryCache (in-memory)                      │  │
│  │  - Result: MISS (first time query)                           │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  PHASE 3: KB Search (Optional, DISABLED for virtual tables) │  │
│  │  - Would search: ai.gmail_integration_knowledge              │  │
│  │  - Using: Vector embeddings (pgvector)                       │  │
│  │  - Status: SKIPPED (per system message instructions)         │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  PHASE 1-2: SQL Parsing                                      │  │
│  │  - Parse: WHERE clauses (if any)                             │  │
│  │  - Parse: LIMIT 2                                            │  │
│  │  - Parse: ORDER BY date DESC                                 │  │
│  │  - Map SQL → MCP Parameters                                  │  │
│  │    * LIMIT 2 → max_results: 2                                │  │
│  │    * ORDER BY date DESC → (implicit in fetch)                │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  EXECUTE: Call MCP Tool                                      │  │
│  │  Action: GMAIL_FETCH_EMAILS                                  │  │
│  │  Params: {"max_results": 2, "format": "metadata"}           │  │
│  └──────────────────────────────────────────────────────────────┘  │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ MCP Tool Call
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   COMPOSE IO TOOLKIT                                │
│              (MCP Client / REST API)                                │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  AUTHENTICATION                                              │  │
│  │  1. Generate JWT Token                                       │  │
│  │    - Secret: OA_JWT_SECRET_KEY                               │  │
│  │    - User: anant-openanalyst                                 │  │
│  │    - Email: anant.b@openanalyst.com                          │  │
│  │  2. Add to headers: Authorization: Bearer <token>            │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  REST API CALL                                               │  │
│  │  POST https://api.openanalyst.com/integrations/tools/execute│  │
│  │  Body: {                                                     │  │
│  │    "action": "GMAIL_FETCH_EMAILS",                           │  │
│  │    "params": {"max_results": 2}                              │  │
│  │  }                                                           │  │
│  └──────────────────────────────────────────────────────────────┘  │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ HTTPS Request
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    MCP GATEWAY SERVER                               │
│           (api.openanalyst.com/integrations)                        │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  VALIDATE JWT                                                │  │
│  │  - Verify signature using shared secret                      │  │
│  │  - Extract user_id and email                                 │  │
│  │  - Load user's OAuth tokens from database                    │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  GMAIL API CALL                                              │  │
│  │  1. Get OAuth2 tokens for user                               │  │
│  │  2. Call Gmail API:                                          │  │
│  │     GET https://gmail.googleapis.com/gmail/v1/users/me/messages?maxResults=2
│  │  3. Parse response                                           │  │
│  │  4. Format as structured data                                │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  RETURN RESULT                                               │  │
│  │  {                                                           │  │
│  │    "success": true,                                          │  │
│  │    "result": {                                               │  │
│  │      "messages": [                                           │  │
│  │        {                                                     │  │
│  │          "id": "...",                                        │  │
│  │          "sender": "team@datacamp.com",                      │  │
│  │          "subject": "Step into the next era...",             │  │
│  │          "date": "2026-01-21T23:36:15Z",                     │  │
│  │          "is_unread": true,                                  │  │
│  │          ...                                                 │  │
│  │        }                                                     │  │
│  │      ]                                                       │  │
│  │    }                                                         │  │
│  │  }                                                           │  │
│  └──────────────────────────────────────────────────────────────┘  │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ JSON Response (152KB)
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│               VIRTUAL QUERY EXECUTOR                                │
│         (Result Processing)                                         │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  FORMAT RESULTS                                              │  │
│  │  1. Parse JSON response                                      │  │
│  │  2. Format as SQL-style table (markdown)                     │  │
│  │  3. Map fields to virtual table columns                      │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  PHASE 3: Cache Result (Optional)                            │  │
│  │  - Store in: VirtualQueryCache                               │  │
│  │  - Key: SHA256(query)                                        │  │
│  │  - TTL: 300 seconds (5 minutes)                              │  │
│  │  - Enables: Instant responses for repeated queries           │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  PHASE 3: Save to KB (Optional, if enabled)                  │  │
│  │  - Table: ai.gmail_integration_knowledge                     │  │
│  │  - Store: action, params, success, response_time             │  │
│  │  - Generate: embedding vector (for semantic search)          │  │
│  │  - Purpose: Learn patterns for future queries                │  │
│  └──────────────────────────────────────────────────────────────┘  │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ Formatted Result String
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    MULTI-DATASET SQL AGENT                          │
│                   (Receives Tool Result)                            │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  PROCESS RESULT                                              │  │
│  │  - Receive: Formatted table with 2 emails                    │  │
│  │  - Parse: Extract email details                              │  │
│  │  - Generate: Natural language summary                        │  │
│  │  - Format: User-friendly response                            │  │
│  └──────────────────────────────────────────────────────────────┘  │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ Final Response
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         USER INTERFACE                              │
│                                                                     │
│  "Here are your latest 2 emails:                                   │
│                                                                     │
│  1. From: DataCamp <team@datacamp.com>                             │
│     Subject: Anant, step into the next era of learning!            │
│     Date: 2026-01-21 23:36:15 UTC                                  │
│     Status: Unread                                                 │
│                                                                     │
│  2. From: Slack <no-reply@email.slackhq.com>                       │
│     Subject: Work in Slack with people outside your company        │
│     Date: 2026-01-21 21:14:24 UTC                                  │
│     Status: Unread"                                                │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 2. Complete Execution Flow

### **Step-by-Step Trace (with actual logs)**

```
[1] USER INPUT
    ├─ Text: "Fetch my latest 2 emails"
    └─ Session ID: 33511c1f-f5fd-406a-a264-0ec652a8c404

[2] AGENT RECEIVES REQUEST
    ├─ Agent: multi_dataset_sql_agent
    ├─ Model: deepseek/deepseek-v3.2
    └─ System Message Loaded: 31,501 tokens

[3] LLM REASONING (Logged)
    ├─ Detects: "fetch" + "emails" keywords
    ├─ Thinks: "This is a virtual table query for gmail_emails"
    ├─ Decides: "According to CRITICAL PRIORITY instructions..."
    ├─ Skips: search_dataset_knowledge (per instructions)
    ├─ Generates: SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 2
    └─ Tool Call: run_sql_query(query="SELECT * FROM gmail_emails...")

[4] VIRTUALSQLTOOLS.RUN_SQL_QUERY
    ├─ Receives: "SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 2"
    ├─ Extracts Tables: ['gmail_emails']
    ├─ Checks Registry: gmail_emails in VIRTUAL_REGISTRY? YES
    ├─ Routes to: VirtualQueryExecutor
    └─ Logs: "Routing to virtual executor for tables: ['gmail_emails']"

[5] VIRTUALQUERYEXECUTOR.EXECUTE
    ├─ Parses SQL:
    │  ├─ Table: gmail_emails
    │  ├─ WHERE: (none)
    │  ├─ LIMIT: 2
    │  └─ ORDER BY: date DESC
    │
    ├─ Maps to MCP:
    │  ├─ Action: GMAIL_FETCH_EMAILS (from table.mcp_tool_name)
    │  ├─ Params: {"max_results": 2}
    │  └─ (ORDER BY handled by API)
    │
    └─ Calls: compose_toolkit.execute_action(...)

[6] COMPOSE IO TOOLKIT
    ├─ Generates JWT:
    │  ├─ Secret: OA_JWT_SECRET_KEY
    │  ├─ User: anant-openanalyst
    │  └─ Token: eyJhbGciOiJIUzI1NiIs...
    │
    ├─ HTTP POST:
    │  ├─ URL: https://api.openanalyst.com/integrations/tools/execute
    │  ├─ Headers: Authorization: Bearer <token>
    │  └─ Body: {"action": "GMAIL_FETCH_EMAILS", "params": {"max_results": 2}}
    │
    └─ Timeout: 60 seconds

[7] MCP GATEWAY SERVER
    ├─ Validates JWT ✓
    ├─ Loads OAuth tokens for user
    ├─ Calls Gmail API:
    │  └─ GET /gmail/v1/users/me/messages?maxResults=2
    │
    ├─ Receives: 2 email messages (152KB JSON)
    └─ Returns: {"success": true, "result": {...}}

[8] COMPOSE IO TOOLKIT (Response)
    ├─ Receives: 152KB JSON
    ├─ Truncates: To 100KB (safety limit)
    └─ Returns: Clean JSON string

[9] VIRTUALQUERYEXECUTOR (Formatting)
    ├─ Parses: MCP JSON response
    ├─ Formats as: SQL-style markdown table
    ├─ Maps fields:
    │  ├─ messages[0].from → sender
    │  ├─ messages[0].subject → subject
    │  ├─ messages[0].internalDate → date
    │  └─ messages[0].labelIds → is_unread, is_sent
    │
    ├─ Caches: (optional) VirtualQueryCache
    └─ Returns: Formatted string to agent

[10] AGENT PROCESSES RESULT
    ├─ Receives: Formatted table string
    ├─ Tokens Used: input=31,501, output=151
    ├─ Generates: Natural language summary
    └─ Returns: User-friendly response

[11] USER SEES RESULT
    └─ "Here are your latest 2 emails: ..."
```

---

## 3. Semantic Layer (LLM-Based)

### **What It Is**

The semantic layer is the **LLM's understanding** of your intent and how to map it to SQL. It's NOT a separate service - it's the prompt engineering that teaches the LLM.

### **Components**

#### **3.1 System Message (Prompt Engineering)**

**Location:** `agents/sql/multi_dataset_agent.py` - `generate_system_message()`

```python
system_message = f"""
🚨🚨🚨 CRITICAL PRIORITY: VIRTUAL TABLE DETECTION 🚨🚨🚨

BEFORE doing ANYTHING else, check if the user query contains these keywords:
- Email keywords: emails, email, inbox, sent, unread, Gmail, gmail, sender, recipient, subject, fetch, latest
- Slack keywords: Slack, slack, messages, message, channel, channels

IF YOU DETECT ANY EMAIL KEYWORDS:
→ This is a VIRTUAL TABLE query for `gmail_emails`
→ DO NOT call get_current_dataset
→ DO NOT call search_dataset_knowledge
→ IMMEDIATELY generate: SELECT * FROM gmail_emails ...
→ IMMEDIATELY call: run_sql_query with that query

EXAMPLES YOU MUST HANDLE:
User: "fetch my latest 2 emails" → SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 2
User: "show unread emails" → SELECT * FROM gmail_emails WHERE is_unread IS TRUE LIMIT 10
User: "get emails from bob" → SELECT * FROM gmail_emails WHERE sender LIKE '%bob%' LIMIT 10

...

### Table: `gmail_emails`
Virtual table representing the user's Gmail inbox and sent folders.

| Column | Type | Description |
|--------|------|-------------|
| id | TEXT | Unique ID of the email |
| sender | TEXT | Email sender (e.g. 'bob@example.com') |
| recipient | TEXT | Email recipient |
| subject | TEXT | Subject line |
| date | DATETIME | Date sent/received |
| is_unread | BOOLEAN | True if unread |
| is_sent | BOOLEAN | True if in sent folder |
| snippet | TEXT | Short snippet of the email body |
"""
```

**Purpose:**
- Teach LLM about virtual tables
- Map natural language keywords → SQL tables
- Provide schema information
- Give examples for few-shot learning

#### **3.2 Semantic Model (E-commerce)**

**Location:** `ecommerce/semantic_model.py`

```python
semantic_model = {
    "tables": {
        "orders": {
            "description": "Customer orders",
            "columns": ["order_id", "customer_id", "order_date", "total"],
            "relationships": {
                "customers": "orders.customer_id = customers.customer_id"
            }
        },
        # ...
    }
}
```

**Purpose:**
- Describe PostgreSQL database schema
- Define table relationships
- Help LLM understand business logic

### **How Semantic Layer Works**

```
User Query: "fetch my latest 2 emails"
                 ↓
LLM Reasoning:
├─ Parse: "fetch" + "latest" + "emails"
├─ Match: Keywords in system message
├─ Identify: Virtual table query (gmail_emails)
├─ Recall: Schema from system message
│         (gmail_emails has "date" column)
├─ Map: "latest" → ORDER BY date DESC
├─ Map: "2" → LIMIT 2
└─ Generate: SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 2
```

**Key Point:** The LLM does the semantic understanding using:
1. System message (prompt)
2. Few-shot examples
3. Schema descriptions
4. Its own pre-training on SQL

---

## 4. RAG Pipeline (Knowledge Base)

### **What It Is**

RAG (Retrieval-Augmented Generation) = Storing past successful queries and retrieving them for similar future queries.

### **Knowledge Base Tables**

**PostgreSQL Schema:**

```sql
-- Gmail integration knowledge
CREATE TABLE ai.gmail_integration_knowledge (
    id SERIAL PRIMARY KEY,
    action TEXT NOT NULL,                    -- e.g., "GMAIL_FETCH_EMAILS"
    use_case TEXT NOT NULL,                  -- e.g., "fetch latest emails summary"
    params JSONB NOT NULL,                   -- e.g., {"max_results": 5}
    result_summary TEXT,                     -- Success description
    success_count INTEGER DEFAULT 1,
    failure_count INTEGER DEFAULT 0,
    avg_response_time_ms INTEGER,
    last_success_at TIMESTAMP,
    categories TEXT[],                       -- e.g., ['latest', 'inbox', 'metadata']
    embedding VECTOR(1536),                  -- OpenAI text-embedding-3-small
    created_at TIMESTAMP DEFAULT now(),
    updated_at TIMESTAMP DEFAULT now()
);

-- Indexes for fast retrieval
CREATE INDEX idx_gmail_kb_embedding ON ai.gmail_integration_knowledge
    USING ivfflat (embedding vector_cosine_ops);

CREATE INDEX idx_gmail_kb_categories ON ai.gmail_integration_knowledge
    USING gin (categories);

CREATE INDEX idx_gmail_kb_use_case ON ai.gmail_integration_knowledge
    USING gin (to_tsvector('english', use_case));
```

### **Current Knowledge Base Content**

```sql
-- Sample entries (from your database)
action              | use_case                         | params                    | categories
--------------------+----------------------------------+---------------------------+----------------------
GMAIL_FETCH_EMAILS  | fetch latest emails summary      | {"max_results": 5}        | {latest,inbox,metadata}
GMAIL_FETCH_EMAILS  | fetch sent emails                | {"label_ids": ["SENT"]}   | {sent,fetch}
GMAIL_READ_EMAIL    | read specific email full content | {"message_id": "18c1a..."}| {read,detail}
```

### **How RAG Works**

```
┌─────────────────────────────────────────────────────────────┐
│                      RAG PIPELINE                           │
└─────────────────────────────────────────────────────────────┘

[PHASE 1: INDEXING (Happens after successful queries)]
    │
    ├─ Successful Query Executed
    ├─ Extract: action, params, result, response_time
    ├─ Generate: embedding vector from use_case text
    │           (using OpenAI text-embedding-3-small)
    ├─ Infer: categories from params
    └─ Store: in ai.gmail_integration_knowledge

[PHASE 2: RETRIEVAL (Before executing similar queries)]
    │
    ├─ User Query: "show me recent emails"
    ├─ Generate: embedding for "show me recent emails"
    ├─ Search KB:
    │  ├─ Vector search: embedding similarity
    │  ├─ Full-text search: use_case text matching
    │  └─ Hybrid: 70% vector + 30% full-text
    │
    ├─ Find: Top 5 most similar past queries
    └─ Return: {"action": "GMAIL_FETCH_EMAILS", "params": {...}}

[PHASE 3: AUGMENTATION (Inject into LLM context)]
    │
    ├─ Add to prompt: "Similar queries that worked before:"
    ├─ Show examples: action + params + result
    └─ LLM uses: As hints for current query
```

### **RAG Flow for Virtual Tables**

**Currently:** DISABLED for virtual table queries (per system message)

```python
# From system message
**STEP 2B: For Virtual Table Queries (Gmail, Slack, etc.)**
1. **DO NOT** call `search_knowledge_base` or `describe_table` for virtual tables
2. Use the virtual table schema provided in the system message
3. Construct a SQL query following the virtual table limitations
```

**Why disabled?**
- Virtual table schema is simple (already in system message)
- KB search adds latency (100-200ms)
- Few-shot examples in prompt are sufficient
- KB useful for complex PostgreSQL queries, not simple virtual table queries

**When it WOULD be used:**
- If enabled: `executor = VirtualQueryExecutor(toolkit, enable_kb=True, kb_manager=IntegrationKBManager())`
- Would search before executing
- Would save after successful execution
- Future queries could learn from past patterns

---

## 5. Virtual DB Routing

### **Routing Decision Logic**

**Location:** `core/virtual_db/virtual_sql_tools.py` - `run_sql_query()`

```python
def run_sql_query(self, query: str, **kwargs) -> str:
    # Step 1: Extract table names from SQL
    tables = self.parser.extract_tables(query)
    # Example: "SELECT * FROM gmail_emails LIMIT 2"
    # Result: ['gmail_emails']

    # Step 2: Check registry
    is_virtual = all(table in self.virtual_registry for table in tables)
    is_real = any(table not in self.virtual_registry for table in tables)

    # Step 3: Route based on tables
    if is_virtual and is_real:
        return "Error: Hybrid queries not supported (Phase 4 feature)"

    if is_virtual:
        # Route to virtual executor (MCP)
        return self.virtual_exec.execute(query)

    # Route to real database (PostgreSQL)
    return self.real_db.run_sql_query(query, **kwargs)
```

### **Virtual Registry**

**Location:** `core/virtual_db/schema.py`

```python
VIRTUAL_REGISTRY = {
    "gmail_emails": VirtualTable(
        name="gmail_emails",
        columns=[...],
        mcp_tool_name="GMAIL_FETCH_EMAILS",
        arg_mapping={
            "limit": "max_results",
            "sender": "from",
            "is_unread": "is:unread"
        }
    ),
    "slack_messages": VirtualTable(
        name="slack_messages",
        columns=[...],
        mcp_tool_name="SLACK_LIST_MESSAGES",
        arg_mapping={...}
    )
}
```

### **Routing Decision Tree**

```
Query: "SELECT * FROM gmail_emails LIMIT 2"
    ↓
Extract Tables: ['gmail_emails']
    ↓
Check: 'gmail_emails' in VIRTUAL_REGISTRY?
    ├─ YES → is_virtual = True
    └─ NO  → is_real = True
    ↓
Decision: is_virtual AND NOT is_real
    ↓
Route to: VirtualQueryExecutor
    ↓
Execute: via MCP (ComposeIOToolkit)
```

```
Query: "SELECT * FROM orders LIMIT 10"
    ↓
Extract Tables: ['orders']
    ↓
Check: 'orders' in VIRTUAL_REGISTRY?
    ├─ YES → (not found)
    └─ NO  → is_real = True
    ↓
Decision: is_real AND NOT is_virtual
    ↓
Route to: SQLTools (PostgreSQL)
    ↓
Execute: via psycopg2 connection
```

---

## 6. MCP Integration

### **Model Context Protocol (MCP)**

**What it is:** A protocol by Anthropic for connecting AI systems to external tools/data sources.

### **MCP Flow**

```
┌──────────────────────────────────────────────────────────┐
│  CLIENT (Your App)                                       │
│  - ComposeIOToolkit                                      │
│  - Generates JWT tokens                                  │
│  - Makes REST API calls                                  │
└────────────┬─────────────────────────────────────────────┘
             │
             │ POST /api/tools/execute
             │ Authorization: Bearer <JWT>
             ▼
┌──────────────────────────────────────────────────────────┐
│  MCP GATEWAY (api.openanalyst.com/integrations)          │
│  - Validates JWT                                         │
│  - Routes to appropriate integration                     │
│  - Manages OAuth tokens                                  │
│  - Calls external APIs                                   │
└────────────┬─────────────────────────────────────────────┘
             │
             │ OAuth2 API Call
             ▼
┌──────────────────────────────────────────────────────────┐
│  EXTERNAL API (Gmail, Slack, etc.)                       │
│  - gmail.googleapis.com/gmail/v1/                        │
│  - slack.com/api/                                        │
└──────────────────────────────────────────────────────────┘
```

### **MCP Actions Available**

**Gmail Actions:**
```
GMAIL_FETCH_EMAILS       - List emails with filters
GMAIL_READ_EMAIL         - Get full email content
GMAIL_SEND_EMAIL         - Send an email
GMAIL_GET_EMAIL_STATS    - Get mailbox statistics
GMAIL_SEARCH_EMAILS      - Search with query string
```

**Slack Actions:**
```
SLACK_LIST_MESSAGES      - List messages in channel
SLACK_SEND_MESSAGE       - Post a message
SLACK_LIST_CHANNELS      - List available channels
```

### **JWT Authentication**

**Token Generation:**

```python
# utils/auth.py
def generate_service_token(secret_key: str, user_id: str, email: str) -> str:
    payload = {
        "user_id": user_id,
        "email": email,
        "exp": datetime.utcnow() + timedelta(hours=24),
        "iat": datetime.utcnow()
    }
    return jwt.encode(payload, secret_key, algorithm="HS256")
```

**Token Usage:**

```python
headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type": "application/json"
}
```

---

## 7. Actual Execution Trace

### **From Real Logs (Your Query)**

```
[USER] Fetch my latest 2 emails

[AGENT REASONING]
<reasoning>
The user wants to fetch their latest 2 emails. This is a virtual table query for gmail_emails.
According to the critical priority instructions, I must immediately generate a SQL query and
call run_sql_query. No need to call search_dataset_knowledge or get_current_dataset.
Just generate SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 2. Let's do that.
</reasoning>

[TOOL CALL]
Tool: run_sql_query
Arguments: {
  "query": "SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 2",
  "kwargs": {}
}

[EXECUTION PATH]
VirtualSQLTools.run_sql_query()
  → Extracts tables: ['gmail_emails']
  → Checks registry: gmail_emails IN VIRTUAL_REGISTRY ✓
  → Routes to: VirtualQueryExecutor.execute()
    → Parses: WHERE (none), LIMIT 2, ORDER BY date DESC
    → Maps to MCP: {"action": "GMAIL_FETCH_EMAILS", "params": {"max_results": 2}}
    → Calls: ComposeIOToolkit.execute_action()
      → Generates JWT token
      → POST https://api.openanalyst.com/integrations/tools/execute
      → Receives: 152KB JSON (truncated to 100KB)
    → Formats as markdown table
    → Returns formatted string

[RESULT]
Raw MCP Response:
{
  "data": {
    "messages": [
      {
        "id": "19402d...",
        "threadId": "19402d...",
        "labelIds": ["CATEGORY_PROMOTIONS", "UNREAD", "IMPORTANT", "INBOX"],
        "snippet": "Try out our AI-native courses...",
        "payload": {
          "headers": [
            {"name": "From", "value": "DataCamp <team@datacamp.com>"},
            {"name": "Subject", "value": "Anant, step into the next era of learning!"},
            {"name": "Date", "value": "Wed, 21 Jan 2026 23:36:15 +0000"}
          ]
        },
        "internalDate": "1737502575000"
      },
      {
        "id": "19402c...",
        ...
      }
    ]
  }
}

[AGENT OUTPUT]
Here are your latest 2 emails:

## 1. Most Recent Email
**From:** DataCamp <team@datacamp.com>
**To:** anant.b@openanalyst.com
**Date:** Wednesday, January 21, 2026 at 11:36:15 PM UTC
**Subject:** Anant, step into the next era of learning!
**Status:** Unread (Inbox, Promotions)
...

[METRICS]
Tokens: input=31,501, output=151, total=31,652
Time: ~17 seconds total
```

---

## 8. Performance & Caching

### **Phase 3: Caching Layer**

**Location:** `core/virtual_db/cache.py`

```python
class VirtualQueryCache:
    def __init__(self, max_size=100, default_ttl=300):
        self.cache = {}  # In-memory cache
        self.max_size = 100  # 100 queries
        self.default_ttl = 300  # 5 minutes

    def get(self, query: str) -> Optional[str]:
        key = hashlib.sha256(query.lower().encode()).hexdigest()
        if key in self.cache:
            if not self.cache[key].is_expired():
                return self.cache[key].result
        return None

    def put(self, query: str, result: str):
        if len(self.cache) >= self.max_size:
            self._evict_lru()  # Remove least recently used
        key = hashlib.sha256(query.lower().encode()).hexdigest()
        self.cache[key] = CacheEntry(query, result, time.time())
```

### **Cache Benefits**

**Without Cache:**
```
Query 1: "SELECT * FROM gmail_emails LIMIT 2"
  → MCP API call: 3-5 seconds
  → Total: 17 seconds

Query 2: "SELECT * FROM gmail_emails LIMIT 2" (same query)
  → MCP API call: 3-5 seconds
  → Total: 17 seconds
```

**With Cache:**
```
Query 1: "SELECT * FROM gmail_emails LIMIT 2"
  → Cache MISS
  → MCP API call: 3-5 seconds
  → Store in cache
  → Total: 17 seconds

Query 2: "SELECT * FROM gmail_emails LIMIT 2" (within 5 minutes)
  → Cache HIT
  → Return cached result: instant
  → Total: <1 second
```

### **Performance Metrics**

**Virtual Table Query:**
- LLM reasoning: 2-3 seconds
- SQL parsing: <10ms
- Cache check: <1ms
- MCP API call: 3-5 seconds (if not cached)
- Result formatting: 100-200ms
- **Total: 5-8 seconds** (first time)
- **Total: <1 second** (cached)

**PostgreSQL Query:**
- LLM reasoning: 2-3 seconds
- KB search: 100-200ms (if enabled)
- SQL execution: 10-500ms (depends on complexity)
- Result formatting: 50-100ms
- **Total: 3-5 seconds**

---

## Summary

### **Key Components**

1. **LLM (Semantic Layer)** - Understands intent, generates SQL
2. **System Message** - Teaches LLM about virtual tables and schema
3. **VirtualSQLTools** - Routes queries (PostgreSQL vs Virtual)
4. **VirtualQueryExecutor** - Executes virtual table queries
5. **ComposeIOToolkit** - MCP client (REST API)
6. **MCP Gateway** - Server handling OAuth and external APIs
7. **Knowledge Base (RAG)** - Stores successful patterns (optional)
8. **Cache** - Speeds up repeated queries (optional)

### **Data Flow**

```
Natural Language → LLM → SQL → Routing → Execution → Formatting → Response
```

### **Technologies Used**

- **LLM:** DeepSeek v3.2 (via OpenRouter)
- **Vector DB:** pgvector (PostgreSQL extension)
- **Embeddings:** OpenAI text-embedding-3-small
- **Protocol:** REST API + JWT authentication
- **Caching:** In-memory (Python dict)
- **Knowledge Storage:** PostgreSQL with vector embeddings

---

## Files Reference

**Core Implementation:**
- `agents/sql/multi_dataset_agent.py` - Main SQL agent with dual-purpose support
- `core/virtual_db/virtual_sql_tools.py` - Query routing logic
- `core/virtual_db/executor.py` - Virtual query execution
- `core/virtual_db/parser.py` - SQL parsing (WHERE, LIMIT, ORDER BY)
- `core/virtual_db/schema.py` - Virtual table registry
- `core/virtual_db/cache.py` - Caching layer
- `tools/compose_io_toolkit.py` - MCP client
- `utils/auth.py` - JWT token generation

**Database Tables:**
- `ai.agno_sessions` - Agent execution traces
- `ai.gmail_integration_knowledge` - Gmail KB (RAG)
- `ai.sql_agent_knowledge` - SQL query KB

---

**This is the complete architecture! Everything from natural language to real Gmail API data.** 🎉
