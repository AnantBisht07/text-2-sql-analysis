# New SQL Agent: Multi-Agent SQL System Architecture

## Executive Summary

**New SQL Agent** is an enhanced SQL Agent system with multi-agent orchestration, intelligent intent detection, automatic schema inference, and LLM-based evaluation. It extends the existing SQL Agent (Doltgres + Qdrant + RAG) with three specialized agents that work together to deliver accurate, validated SQL responses.

**Status:** Architecture & Research Phase
**Foundation:** Existing SQL Agent (all current functionality preserved)
**New Capabilities:** Intent clarification, schema generation, response evaluation with retry loops

---

## Table of Contents

1. [System Overview](#system-overview)
2. [Data Context](#data-context)
3. [Multi-Agent Architecture](#multi-agent-architecture)
4. [Detailed System Flow](#detailed-system-flow)
5. [Agent Specifications](#agent-specifications)
6. [Evaluation Loop Mechanics](#evaluation-loop-mechanics)
7. [Schema Agent Architecture](#schema-agent-architecture)
8. [Query Type Classification](#query-type-classification)
9. [Technical Implementation Components](#technical-implementation-components)
10. [Research & Industry Best Practices](#research--industry-best-practices)
11. [Implementation Phases](#implementation-phases)
12. [Success Metrics](#success-metrics)

---

## System Overview

┌──────────────────────────────────────────────────────────────────────┐
│                         New SQL Agent System                             │
│                    (Orchestrated by Main SQL Agent)                   │
├──────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  User Query                                                          │
│      ↓                                                               │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  STEP 1: User Query Reception                              │    │
│  │  - Receive natural language query                          │    │
│  │  - Initialize session context                              │    │
│  └────────────────────────────────────────────────────────────┘    │
│      ↓                                                               │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  STEP 2: Intent Agent (Intent Detection & Clarification)   │    │
│  │  - Analyze user intent                                     │    │
│  │  - Classify query type (INJECTION | OUTPUT)                │    │
│  │  - Ask clarifying questions if ambiguous                   │    │
│  │  → Output: Clarified Intent + Query Type                   │    │
│  └────────────────────────────────────────────────────────────┘    │
│      ↓                                                               │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  STEP 3: Intent → RAG Mapping & Routing                    │    │
│  │                                                             │    │
│  │  If OUTPUT Query:                                          │    │
│  │    - Map intent to data source (schema)                    │    │
│  │    - Search RAG for similar past queries                   │    │
│  │    - Retrieve relevant patterns                            │    │
│  │    → Proceed to Step 4 (SQL Generation)                    │    │
│  │                                                             │    │
│  │  If INJECTION Query:                                       │    │
│  │    - Route to Schema Agent FIRST                           │    │
│  │    - Schema Agent: Analyze, Create, Load                   │    │
│  │    - THEN do RAG Mapping:                                  │    │
│  │      * Register new schema in system                       │    │
│  │      * Search RAG for similar injection patterns           │    │
│  │      * Update available schemas list                       │    │
│  │      * Prepare semantic model                              │    │
│  │    → Proceed to Step 4 (Evaluation)                        │    │
│  │                                                             │    │
│  │  → Output: Execution Context + RAG Patterns + Schema Info  │    │
│  └────────────────────────────────────────────────────────────┘    │
│      ↓                                                               │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  STEP 4: Agent Judge (Decision Execution + Evaluation)     │    │
│  │  ┌──────────────────────────────────────────────────┐     │    │
│  │  │ 4A: Generate SQL / Execute Operation             │     │    │
│  │  │  - Generate SQL query (for OUTPUT)                │     │    │
│  │  │  - Or trigger Schema Agent (for INJECTION)        │     │    │
│  │  │  - Execute query against database                 │     │    │
│  │  └──────────────────────────────────────────────────┘     │    │
│  │      ↓                                                      │    │
│  │  ┌──────────────────────────────────────────────────┐     │    │
│  │  │ 4B: Judge Evaluation (Agno AgentAsJudgeEval)     │     │    │
│  │  │  - Check: Does response match intent?            │     │    │
│  │  │  - Check: Is SQL syntactically correct?          │     │    │
│  │  │  - Check: Are results semantically accurate?     │     │    │
│  │  │  - Calculate confidence score (0-10)             │     │    │
│  │  └──────────────────────────────────────────────────┘     │    │
│  │      ↓                                                      │    │
│  │  ┌──────────────────────────────────────────────────┐     │    │
│  │  │ 4C: Evaluation Decision                          │     │    │
│  │  │  If confidence >= threshold:                     │     │    │
│  │  │    → Proceed to Step 5                           │     │    │
│  │  │  If confidence < threshold:                      │     │    │
│  │  │    → EVALUATION LOOP                             │     │    │
│  │  └──────────────────────────────────────────────────┘     │    │
│  └────────────────────────────────────────────────────────────┘    │
│      ↓ (if LOW confidence)                                          │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  EVALUATION LOOP (Retry Logic)                             │    │
│  │  1. Search RAG for better patterns                         │    │
│  │  2. Re-analyze intent with available data context          │    │
│  │  3. Generate new SQL approach                              │    │
│  │  4. Compare with previous attempt                          │    │
│  │  5. Evaluate again (4B)                                    │    │
│  │  6. Max retries: 3                                         │    │
│  │  7. If still failing → Ask user for clarification          │    │
│  └────────────────────────────────────────────────────────────┘    │
│      ↓ (back to 4A)                                                 │
│      ↓ (if HIGH confidence)                                         │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  STEP 5: Output & Knowledge Base Save                      │    │
│  │  - Format and return results to user                       │    │
│  │  - If confidence >= save_threshold:                        │    │
│  │    - Save query to RAG KB (Doltgres + Qdrant)              │    │
│  │    - Create Dolt commit for versioning                     │    │
│  │  - Update session history                                  │    │
│  └────────────────────────────────────────────────────────────┘    │
│                                                                       │
└──────────────────────────────────────────────────────────────────────┘
```

### Key Design Principles

1. **Separation of Concerns**: Each agent has a single, well-defined responsibility
2. **Orchestration Pattern**: Main SQL Agent acts as intelligent dispatcher (routing pattern)
3. **Evaluation-Driven**: Quality gates at execution with retry mechanisms
4. **RAG-First**: Leverage past knowledge before generating new solutions
5. **User-Centric**: Clarify ambiguity through conversation, not assumptions
6. **Versioned Knowledge**: All successful queries tracked in Doltgres with Git-like commits

---

## Data Context

### Test Dataset: Marketing Campaign Data

**File:** `marketing-data.csv`

**Description:** Bank marketing campaign dataset with customer demographics and campaign results

**Schema:**

| Column | Type | Description |
|--------|------|-------------|
| age | INT | Customer age |
| job | VARCHAR | Job type (management, technician, etc.) |
| marital | VARCHAR | Marital status (married, single, divorced) |
| education | VARCHAR | Education level (primary, secondary, tertiary) |
| default | VARCHAR | Has credit default? (yes/no) |
| balance | INT | Account balance |
| housing | VARCHAR | Has housing loan? (yes/no) |
| loan | VARCHAR | Has personal loan? (yes/no) |
| contact | VARCHAR | Contact communication type |
| day | INT | Last contact day of month |
| month | VARCHAR | Last contact month |
| duration | INT | Last contact duration (seconds) |
| campaign | INT | Number of contacts in this campaign |
| pdays | INT | Days since last contact from previous campaign |
| previous | INT | Number of contacts before this campaign |
| poutcome | VARCHAR | Outcome of previous campaign |
| is_success | VARCHAR | Did customer subscribe? (yes/no) - TARGET |

**Total Rows:** ~45,000+
**Use Case:** Marketing campaign analysis, customer segmentation, success prediction

**Test Schema Location:** Will be created in `marketing` schema in Doltgres

---

## Multi-Agent Architecture

### Three Core Agents + Main Orchestrator

```
┌─────────────────────────────────────────────────────────────────┐
│                     Main SQL Agent                              │
│                   (Orchestrator/Router)                         │
│  - Receives user input                                          │
│  - Coordinates agent execution                                  │
│  - Manages session state                                        │
│  - Handles final response formatting                            │
│                                                                  │
│  ┌────────────┐    ┌────────────┐    ┌────────────┐           │
│  │   Intent   │    │   Schema   │    │    Judge   │           │
│  │   Agent    │    │   Agent    │    │   Agent    │           │
│  │ (Clarify)  │    │ (Infer)    │    │ (Evaluate) │           │
│  └────────────┘    └────────────┘    └────────────┘           │
└─────────────────────────────────────────────────────────────────┘
```

### Agent Instances (Separate Agno Agent Objects)

Each agent is a distinct `Agent` instance with specialized instructions:

```python
# Pseudo-code structure
intent_agent = Agent(
    name="Intent Clarification Agent",
    instructions="Analyze user queries to extract precise intent...",
    model="gpt-4",
    tools=[ask_clarifying_question, classify_query_type]
)

schema_agent = Agent(
    name="Schema Generation Agent",
    instructions="Infer database schema from data files...",
    model="gpt-4",
    tools=[analyze_csv, generate_ddl, create_tables]
)

judge_agent = Agent(
    name="SQL Quality Judge Agent",
    instructions="Evaluate SQL quality and semantic accuracy...",
    model="gpt-4-turbo",
    evaluator=True
)
```

---

## Detailed System Flow

### Example 1: Simple OUTPUT Query (High Confidence)

**User Query:** "Show me customers over 50 years old"

```
STEP 1: Query Received
  Input: "Show me customers over 50 years old"

STEP 2: Intent Agent
  Analysis: "User wants to filter customers by age"
  Query Type: OUTPUT
  Intent Clarity: HIGH (no questions needed)
  Output: {
    "intent": "filter_customers_by_age",
    "query_type": "OUTPUT",
    "entities": {"age_threshold": 50},
    "confidence": 0.95
  }

STEP 3: Intent → RAG Mapping
  RAG Search: "customers filter by age"
  Found: 2 similar queries
    - "Show customers under 30" (similarity: 0.88)
    - "List customers by age group" (similarity: 0.82)
  Data Source: marketing.customers
  Output: {
    "schema": "marketing",
    "table": "customers",
    "rag_patterns": [
      "SELECT * FROM {table} WHERE age {operator} {value}"
    ]
  }

STEP 4A: Generate & Execute
  Generated SQL: SELECT * FROM marketing.customers WHERE age > 50;
  Execution: Success
  Rows Returned: 15,234
  Execution Time: 45ms

STEP 4B: Judge Evaluation
  Criteria:
    ✓ SQL is syntactically correct
    ✓ Filters correctly match intent (age > 50)
    ✓ Results are non-empty and reasonable
    ✓ Query is efficient (single table, indexed column)
  Confidence Score: 9.5/10

STEP 4C: Decision
  Confidence >= Threshold (9.5 >= 7.0)
  → Proceed to Step 5

STEP 5: Output & Save
  - Return 15,234 rows to user
  - Save to RAG KB:
    * Question: "Show me customers over 50 years old"
    * Query: "SELECT * FROM marketing.customers WHERE age > 50"
    * Summary: "Age-based customer filter"
    * Confidence: 9.5
  - Dolt Commit: "Saved query: Age filter over 50"
```

---

### Example 2: Ambiguous Query (Needs Clarification)

**User Query:** "Give me the analysis"

```
STEP 1: Query Received
  Input: "Give me the analysis"

STEP 2: Intent Agent
  Analysis: "Query is too vague - what type of analysis?"
  Query Type: UNCLEAR
  Intent Clarity: LOW

  Agent Response: "I need more information to help you:
    1. What type of analysis? (Campaign performance? Customer demographics? Success prediction?)
    2. For which time period?
    3. What level of detail? (Summary or detailed breakdown?)"

  User Reply: "Campaign performance by age group for last quarter"

  Re-Analysis:
    Intent: "Analyze campaign success rates segmented by age groups"
    Query Type: OUTPUT
    Time Filter: "last quarter"
    Grouping: "age group"
    Confidence: 0.92

  Output: {
    "intent": "campaign_performance_by_age_group",
    "query_type": "OUTPUT",
    "entities": {
      "metric": "success_rate",
      "grouping": "age_group",
      "time_filter": "last_quarter"
    },
    "confidence": 0.92
  }

STEP 3: Intent → RAG Mapping
  RAG Search: "campaign performance by age group"
  Found: 1 similar query
    - "Campaign success by job type" (similarity: 0.79)
  Pattern: GROUP BY analysis with success rate calculation
  Output: {
    "schema": "marketing",
    "table": "customers",
    "rag_patterns": [
      "SELECT {group_column}, COUNT(*) as total,
       SUM(CASE WHEN is_success='yes' THEN 1 ELSE 0 END) as successes,
       ROUND(100.0 * SUM(CASE WHEN is_success='yes' THEN 1 ELSE 0 END) / COUNT(*), 2) as success_rate
       FROM {table}
       WHERE {time_filter}
       GROUP BY {group_column}
       ORDER BY success_rate DESC"
    ]
  }

STEP 4A: Generate & Execute
  Generated SQL:
    SELECT
      CASE
        WHEN age < 30 THEN '18-29'
        WHEN age < 40 THEN '30-39'
        WHEN age < 50 THEN '40-49'
        WHEN age < 60 THEN '50-59'
        ELSE '60+'
      END as age_group,
      COUNT(*) as total_customers,
      SUM(CASE WHEN is_success='yes' THEN 1 ELSE 0 END) as successes,
      ROUND(100.0 * SUM(CASE WHEN is_success='yes' THEN 1 ELSE 0 END) / COUNT(*), 2) as success_rate_pct
    FROM marketing.customers
    WHERE month IN ('oct', 'nov', 'dec')  -- Q4
    GROUP BY age_group
    ORDER BY success_rate_pct DESC;

  Execution: Success
  Rows Returned: 5 (age groups)

STEP 4B: Judge Evaluation
  Criteria:
    ✓ SQL matches clarified intent (age grouping, success rate)
    ✓ Time filter applied correctly (Q4 months)
    ✓ Results show logical distribution
    ✓ Grouping and aggregation are correct
  Confidence Score: 8.8/10

STEP 4C: Decision
  Confidence >= Threshold (8.8 >= 7.0)
  → Proceed to Step 5

STEP 5: Output & Save
  - Return age group analysis (5 rows)
  - Save to RAG KB
```

---

### Example 3: Low Confidence (Evaluation Loop)

**User Query:** "What's the best time to contact customers?"

```
STEP 1: Query Received
  Input: "What's the best time to contact customers?"

STEP 2: Intent Agent
  Analysis: "User wants to optimize contact timing based on success rates"
  Query Type: OUTPUT
  Intent Clarity: MEDIUM
  Output: {
    "intent": "optimize_contact_timing",
    "query_type": "OUTPUT",
    "entities": {"optimization_metric": "success_rate", "dimension": "time"},
    "confidence": 0.85
  }

STEP 3: Intent → RAG Mapping
  RAG Search: "best time contact optimization"
  Found: 0 similar queries (new pattern!)
  Output: {
    "schema": "marketing",
    "table": "customers",
    "rag_patterns": [] (empty - agent must figure it out)
  }

STEP 4A: Generate & Execute (First Attempt)
  Generated SQL:
    SELECT month, COUNT(*) as total,
           SUM(CASE WHEN is_success='yes' THEN 1 ELSE 0 END) as successes
    FROM marketing.customers
    GROUP BY month
    ORDER BY successes DESC;

  Execution: Success
  Rows Returned: 12 (months)

STEP 4B: Judge Evaluation (First Attempt)
  Criteria:
    ✓ SQL is syntactically correct
    ✗ Query only looks at month, not time of day or day of week
    ✗ Doesn't calculate success rate (just counts)
    ✗ Missing important dimensions (duration, day, campaign timing)
  Confidence Score: 4.2/10 ❌

STEP 4C: Decision
  Confidence < Threshold (4.2 < 7.0)
  → ENTER EVALUATION LOOP

═══════════════════════════════════════════════════════════
EVALUATION LOOP - Iteration 1
═══════════════════════════════════════════════════════════

  Loop Step 1: Search RAG for Better Patterns
    Search: "time analysis success rate"
    Found: "Campaign analysis by duration" (similarity: 0.72)
    Pattern: Consider duration as a factor

  Loop Step 2: Re-analyze Intent with Data Context
    Available columns related to time:
      - day (1-31)
      - month (jan-dec)
      - duration (seconds of call)
    Insight: "best time" could mean:
      1. Best month
      2. Best day of month
      3. Best call duration range
    Re-analyzed Intent: Need multi-dimensional time analysis

  Loop Step 3: Generate New SQL
    New Generated SQL:
      SELECT
        month,
        CASE
          WHEN day <= 10 THEN 'Early Month'
          WHEN day <= 20 THEN 'Mid Month'
          ELSE 'Late Month'
        END as period,
        CASE
          WHEN duration < 180 THEN 'Short (<3min)'
          WHEN duration < 300 THEN 'Medium (3-5min)'
          ELSE 'Long (>5min)'
        END as call_length,
        COUNT(*) as total,
        ROUND(100.0 * SUM(CASE WHEN is_success='yes' THEN 1 ELSE 0 END) / COUNT(*), 2) as success_rate
      FROM marketing.customers
      GROUP BY month, period, call_length
      HAVING COUNT(*) >= 100  -- Statistical significance
      ORDER BY success_rate DESC
      LIMIT 20;

    Execution: Success
    Rows Returned: 20 (top combinations)

  Loop Step 4: Compare with Previous
    Previous: Only month grouping, no success rate
    New: Month + period + duration, with success rate calculation
    Improvement: ✓ More comprehensive analysis

  Loop Step 5: Evaluate Again
    Criteria:
      ✓ SQL is syntactically correct
      ✓ Multi-dimensional time analysis
      ✓ Success rate calculated properly
      ✓ Statistical significance filter (HAVING)
      ✓ Results ordered by effectiveness
    Confidence Score: 8.5/10 ✓

  Loop Step 6: Decision
    Confidence >= Threshold (8.5 >= 7.0)
    → EXIT LOOP, Proceed to Step 5

═══════════════════════════════════════════════════════════

STEP 5: Output & Save
  - Return top 20 time combinations
  - Save to RAG KB (now future queries can use this pattern!)
  - Dolt Commit: "Saved query: Multi-dimensional contact timing analysis"
```

---

### Example 4: INJECTION Query (Schema Agent)

**User Query:** "I have a new customer dataset from Q1 2026, please load it for analysis. Here's the file: customers_q1_2026.csv"

```
STEP 1: Query Received
  Input: "I have a new customer dataset from Q1 2026, please load it..."
  Attachment: customers_q1_2026.csv

STEP 2: Intent Agent
  Analysis: "User wants to inject/load new data into the system"
  Query Type: INJECTION (not OUTPUT!)
  Intent Clarity: HIGH
  Output: {
    "intent": "data_injection",
    "query_type": "INJECTION",
    "entities": {
      "data_source": "customers_q1_2026.csv",
      "time_period": "Q1 2026",
      "action": "load_and_prepare"
    },
    "confidence": 0.98
  }

STEP 3A: Route to Schema Agent (INJECTION detected)
  Output: {
    "route": "SCHEMA_AGENT",
    "action": "analyze_and_load"
  }

STEP 3B: Schema Agent Execution

  Schema Agent Activities:

  1. File Analysis
     - Read CSV header
     - Sample first 1000 rows
     - Detect data types
     - Identify primary keys
     - Check for nulls/missing values

  2. Schema Generation
     Generated DDL:
       CREATE SCHEMA IF NOT EXISTS customers_q1_2026;

       CREATE TABLE customers_q1_2026.customer_data (
         customer_id SERIAL PRIMARY KEY,
         name VARCHAR(255) NOT NULL,
         email VARCHAR(255) UNIQUE,
         signup_date DATE,
         purchase_amount DECIMAL(10,2),
         region VARCHAR(100),
         is_active BOOLEAN DEFAULT true,
         created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
       );

       CREATE INDEX idx_signup_date ON customers_q1_2026.customer_data(signup_date);
       CREATE INDEX idx_region ON customers_q1_2026.customer_data(region);

  3. Data Loading
     - Create schema in Doltgres
     - Load CSV data (batch insert)
     - Validate data integrity
     - Create Dolt commit

  4. Result
     - Rows loaded: 12,450
     - Schema: customers_q1_2026
     - Table: customer_data
     - Indexes: 2
     - Dolt Commit: "Loaded Q1 2026 customer data - 12,450 rows"

STEP 3C: RAG Mapping (AFTER Schema Agent Completes)

  Now that schema is created and data is loaded, map to RAG:

  1. Register New Schema
     - Add "customers_q1_2026" to system's available_schemas list
     - Create semantic model for new schema
     - Update SQL Agent's knowledge of available data sources

  2. Search RAG for Similar Patterns
     RAG Search: "customer data injection Q1 2026"
     Found: Previous Q4 2025 customer load (similarity: 0.91)
     Pattern: "Similar schema structure, same columns"

  3. Prepare for Future Queries
     - System now knows: "User has Q1 2026 customer data"
     - Next query: "Show me Q1 customers" → will use customers_q1_2026
     - Schema is searchable via RAG

  4. Update Context
     Output: {
       "new_schema": "customers_q1_2026",
       "available_for_queries": True,
       "rag_patterns": ["Similar to Q4 2025 customer data"],
       "semantic_model_updated": True
     }

STEP 4A: Judge Evaluation (Schema Quality)
  Criteria:
    ✓ Schema created successfully
    ✓ Data types are appropriate
    ✓ Primary keys and indexes defined
    ✓ All rows loaded without errors
    ✓ Data integrity maintained
    ✓ Schema registered in RAG (Step 3C completed)
  Confidence Score: 9.2/10

STEP 4B: Decision
  Confidence >= Threshold (9.2 >= 7.0)
  → Proceed to Step 5

STEP 5: Output & Save
  Response to User:
    "✓ Successfully loaded your Q1 2026 customer dataset!

    Summary:
    - Schema: customers_q1_2026
    - Table: customer_data
    - Rows: 12,450
    - Columns: 8

    You can now query this data. For example:
    'Show me Q1 2026 customers from the Western region'
    or
    'What's the average purchase amount in Q1 2026?'"

  Save to RAG KB:
    - Query: "Load Q1 2026 customer data from CSV"
    - Action: Schema generation + data load
    - Result: 12,450 rows in customers_q1_2026.customer_data
```

---

## Agent Specifications

### 1. Intent Agent

**Purpose:** Clarify user intent and classify query type

**Responsibilities:**
- Analyze natural language queries
- Extract entities and intent
- Classify as INJECTION or OUTPUT
- Ask clarifying questions if ambiguous
- Assign confidence score to intent understanding

**Inputs:**
- User query (string)
- Session context (optional)

**Outputs:**
```python
{
  "intent": str,  # Structured intent name
  "query_type": "INJECTION" | "OUTPUT",
  "entities": dict,  # Extracted entities
  "confidence": float,  # 0.0 to 1.0
  "clarifications": list[str]  # Questions asked (if any)
}
```

**Agno Implementation:**
```python
intent_agent = Agent(
    name="Intent Clarification Agent",
    model="gpt-4",
    instructions="""
    You are an intent classification expert for a SQL analysis system.

    Your role:
    1. Analyze user queries to extract precise intent
    2. Classify queries as either:
       - INJECTION: User wants to load/inject new data
       - OUTPUT: User wants to query existing data
    3. If intent is unclear, ask specific clarifying questions
    4. Extract key entities (tables, columns, filters, time ranges)
    5. Assign confidence score (0.0 to 1.0)

    Query Type Examples:
    - INJECTION: "Load this CSV file", "I have new data to add"
    - OUTPUT: "Show me customers", "What's the average sales?"

    When to ask questions:
    - Vague queries: "Give me the analysis" → Ask what type
    - Missing parameters: "Show trends" → Ask time period
    - Ambiguous entities: "the data" → Ask which dataset

    Always provide structured output with intent, query_type, entities, confidence.
    """,
    tools=[ask_clarifying_question],
    response_model=IntentOutput
)
```

**Example Interactions:**

*Clear Intent:*
```
User: "Show me all customers from California"
Intent Agent: {
  "intent": "filter_customers_by_region",
  "query_type": "OUTPUT",
  "entities": {"table": "customers", "filter": "state='CA'"},
  "confidence": 0.95
}
```

*Ambiguous Intent:*
```
User: "Analyze the campaign"
Intent Agent: "I need clarification:
  1. Which campaign? (Q1 2026, Holiday 2025, or all campaigns?)
  2. What metrics? (Success rate, ROI, reach, conversions?)
  3. Grouped by? (Time period, demographics, channels?)"

User: "Q1 2026 campaign, success rate by age group"
Intent Agent: {
  "intent": "campaign_analysis_by_age",
  "query_type": "OUTPUT",
  "entities": {
    "campaign": "Q1 2026",
    "metric": "success_rate",
    "grouping": "age_group"
  },
  "confidence": 0.93
}
```

---

### 2. Schema Agent

**Purpose:** Generate database schemas from raw data and load datasets

**Responsibilities:**
- Analyze CSV/data files
- Infer column types and constraints
- Generate DDL statements
- Create schemas and tables in Doltgres
- Load data with validation
- Create appropriate indexes

**Architecture Status:** Full architecture designed, basic implementation for testing

**Inputs:**
- Data file path or URL
- Optional: User description
- Optional: Schema preferences

**Outputs:**
```python
{
  "schema_name": str,
  "table_name": str,
  "ddl": str,  # CREATE TABLE statement
  "rows_loaded": int,
  "columns": list[dict],  # Column definitions
  "indexes": list[str],
  "dolt_commit_hash": str
}
```

**Agno Implementation:**
```python
schema_agent = Agent(
    name="Schema Generation Agent",
    model="gpt-4",
    instructions="""
    You are a database schema expert for automatic data ingestion.

    Your role:
    1. Analyze CSV/data files to understand structure
    2. Infer appropriate SQL data types
    3. Identify primary keys and relationships
    4. Generate optimal CREATE TABLE statements
    5. Create indexes for commonly queried columns
    6. Load data with integrity checks

    Type Inference Rules:
    - Integer patterns → INT/BIGINT
    - Decimal patterns → DECIMAL(p,s)
    - Date/time patterns → DATE/TIMESTAMP
    - Boolean (yes/no, true/false) → BOOLEAN
    - Email patterns → VARCHAR with UNIQUE
    - Long text → TEXT
    - Categorical (low cardinality) → VARCHAR with INDEX

    Index Strategy:
    - Always index primary keys
    - Index foreign keys
    - Index commonly filtered columns (dates, categories)
    - Index columns used in JOINs

    Naming Conventions:
    - Schema: lowercase, use underscores
    - Tables: plural form, lowercase
    - Columns: lowercase, descriptive
    - Indexes: idx_{column_name}
    """,
    tools=[read_csv, generate_ddl, create_schema, load_data, create_indexes],
    response_model=SchemaOutput
)
```

**For Testing (marketing-data.csv):**

Manual schema created in: `datasets/marketing/schema.py`

```python
# datasets/marketing/schema.py
MARKETING_SCHEMA = {
    "name": "marketing",
    "tables": [
        {
            "name": "customers",
            "description": "Bank marketing campaign customer data",
            "columns": [
                {"name": "customer_id", "type": "SERIAL", "primary_key": True},
                {"name": "age", "type": "INTEGER"},
                {"name": "job", "type": "VARCHAR(50)"},
                {"name": "marital", "type": "VARCHAR(20)"},
                {"name": "education", "type": "VARCHAR(20)"},
                {"name": "default", "type": "BOOLEAN"},
                {"name": "balance", "type": "INTEGER"},
                {"name": "housing", "type": "BOOLEAN"},
                {"name": "loan", "type": "BOOLEAN"},
                {"name": "contact", "type": "VARCHAR(20)"},
                {"name": "day", "type": "INTEGER"},
                {"name": "month", "type": "VARCHAR(10)"},
                {"name": "duration", "type": "INTEGER"},
                {"name": "campaign", "type": "INTEGER"},
                {"name": "pdays", "type": "INTEGER"},
                {"name": "previous", "type": "INTEGER"},
                {"name": "poutcome", "type": "VARCHAR(20)"},
                {"name": "is_success", "type": "BOOLEAN"}
            ],
            "indexes": [
                "idx_age",
                "idx_job",
                "idx_month",
                "idx_is_success"
            ]
        }
    ]
}
```

**Future: Dynamic Schema Generation**

When fully implemented, Schema Agent will:
1. Accept any CSV/JSON/Excel file
2. Analyze structure automatically
3. Propose schema to user for approval
4. Create and load dynamically

---

### 3. Judge Agent

**Purpose:** Evaluate SQL query quality and response accuracy using LLM-as-judge

**Responsibilities:**
- Validate SQL syntax correctness
- Check semantic accuracy (does it match intent?)
- Evaluate result reasonableness
- Calculate confidence scores
- Trigger evaluation loop if quality is low

**Framework:** Agno's `AgentAsJudgeEval`

**Evaluation Criteria:**

1. **Syntactic Correctness** (Weight: 20%)
   - Valid SQL syntax
   - No parser errors
   - Proper use of functions/operators

2. **Semantic Accuracy** (Weight: 30%)
   - Query matches stated intent
   - Filters are correct
   - Joins are logical
   - Aggregations are appropriate

3. **Result Quality** (Weight: 25%)
   - Results are non-empty (when expected)
   - Row count is reasonable
   - Values make semantic sense
   - No obvious data errors

4. **Efficiency** (Weight: 15%)
   - Uses indexes where possible
   - Avoids unnecessary subqueries
   - Reasonable execution time

5. **Completeness** (Weight: 10%)
   - All requested information included
   - No missing columns
   - Proper sorting/limiting

**Scoring Strategy:** Numeric (1-10 scale)

**Threshold:** 7.0 (queries scoring below trigger evaluation loop)

**Agno Implementation:**

```python
from agno.evals import AgentAsJudgeEval

# Define evaluation criteria
SQL_QUALITY_CRITERIA = """
Evaluate the SQL query and its results based on:

1. Syntactic Correctness (20%):
   - Is the SQL syntactically valid?
   - Are functions used correctly?
   - Are there any parser errors?

2. Semantic Accuracy (30%):
   - Does the query match the user's intent?
   - Are filters and conditions correct?
   - Are joins appropriate?
   - Are aggregations logical?

3. Result Quality (25%):
   - Are results reasonable?
   - Is the row count expected?
   - Do values make semantic sense?

4. Efficiency (15%):
   - Are indexes utilized?
   - Is execution time acceptable?
   - Are there unnecessary operations?

5. Completeness (10%):
   - Is all requested information present?
   - Are columns properly selected?
   - Is sorting/limiting correct?

Score from 1-10 where:
- 1-3: Major issues, query is incorrect
- 4-6: Query works but has problems
- 7-8: Good query with minor improvements possible
- 9-10: Excellent query, optimal solution

Provide:
- Overall score (1-10)
- Detailed reasoning for each criterion
- Specific improvement suggestions if score < 7
"""

# Create judge evaluation
judge_eval = AgentAsJudgeEval(
    criteria=SQL_QUALITY_CRITERIA,
    scoring_strategy="numeric",  # 1-10 scale
    threshold=7.0,  # Minimum acceptable score
    evaluator_agent=judge_agent,  # Custom judge agent
    on_fail=handle_evaluation_failure,  # Callback for low scores
    additional_guidelines="""
    Special considerations:
    - Marketing data has ~45k rows
    - Common queries involve age, job, campaign metrics
    - Success rate is key metric (is_success column)
    - Month/day columns are for timing analysis
    """
)

# Custom judge agent for domain-specific evaluation
judge_agent = Agent(
    name="SQL Quality Judge",
    model="gpt-4-turbo",  # More capable model for evaluation
    instructions="""
    You are an expert SQL query evaluator with deep knowledge of:
    - SQL syntax and best practices
    - Database query optimization
    - Marketing analytics domain
    - Data quality assessment

    Evaluate queries rigorously but fairly. Consider:
    - Intent match is most important
    - Small syntax variations are acceptable if correct
    - Performance matters but correctness matters more
    - Domain knowledge (marketing metrics, campaign analysis)

    Be specific in your feedback. If score < 7, explain:
    - What is wrong
    - Why it's a problem
    - How to fix it
    """
)

# Evaluation execution
def evaluate_sql_response(user_query, intent, generated_sql, execution_result):
    """Evaluate SQL query using Judge Agent."""

    # Prepare evaluation input
    input_context = {
        "user_query": user_query,
        "intent": intent,
        "generated_sql": generated_sql,
        "execution_result": execution_result
    }

    # Run evaluation
    eval_result = judge_eval.run(
        input=input_context,
        output=generated_sql
    )

    return eval_result
```

**Evaluation Result Structure:**

```python
{
  "score": float,  # 1-10
  "passed": bool,  # score >= threshold
  "reasoning": {
    "syntactic_correctness": {"score": float, "feedback": str},
    "semantic_accuracy": {"score": float, "feedback": str},
    "result_quality": {"score": float, "feedback": str},
    "efficiency": {"score": float, "feedback": str},
    "completeness": {"score": float, "feedback": str}
  },
  "suggestions": list[str],  # Improvement suggestions
  "confidence": float  # 0.0 to 1.0
}
```

---

## Evaluation Loop Mechanics

### Loop Trigger Conditions

Evaluation loop is triggered when:
1. Judge confidence score < threshold (7.0)
2. SQL execution fails
3. Results are empty when data is expected
4. Results contain obvious errors

### Loop Flow

```python
MAX_RETRIES = 3
CONFIDENCE_THRESHOLD = 7.0

def evaluation_loop(user_query, intent, initial_sql, initial_result, iteration=1):
    """
    Retry logic for low-confidence SQL queries.
    """

    if iteration > MAX_RETRIES:
        # Max retries reached - ask user for help
        return ask_user_for_clarification(user_query, iteration_history)

    print(f"Evaluation Loop - Iteration {iteration}")

    # Step 1: Search RAG for better patterns
    better_patterns = search_rag_deeper(
        query=user_query,
        intent=intent,
        failed_sql=initial_sql,
        failure_reason=initial_result.get("eval_feedback")
    )

    # Step 2: Re-analyze intent with richer context
    enhanced_intent = re_analyze_with_context(
        original_intent=intent,
        available_data=get_available_schema_context(),
        failed_attempt=initial_sql,
        rag_patterns=better_patterns
    )

    # Step 3: Generate new SQL with improvements
    new_sql = generate_improved_sql(
        query=user_query,
        enhanced_intent=enhanced_intent,
        rag_patterns=better_patterns,
        avoid=initial_sql  # Don't repeat same mistake
    )

    # Step 4: Compare with previous attempt
    comparison = compare_sql_approaches(
        previous=initial_sql,
        new=new_sql,
        intent=enhanced_intent
    )

    print(f"SQL Comparison:")
    print(f"  Previous issues: {comparison['prev_issues']}")
    print(f"  New improvements: {comparison['improvements']}")

    # Step 5: Execute and evaluate new SQL
    new_result = execute_sql(new_sql)
    new_eval = judge_eval.run(
        input={"query": user_query, "intent": enhanced_intent},
        output={"sql": new_sql, "result": new_result}
    )

    print(f"  New confidence: {new_eval['score']}/10")

    # Step 6: Decision
    if new_eval['score'] >= CONFIDENCE_THRESHOLD:
        print(f"✓ Evaluation passed on iteration {iteration}")
        return {"sql": new_sql, "result": new_result, "eval": new_eval}
    else:
        print(f"✗ Still below threshold, retry...")
        # Recursive retry
        return evaluation_loop(
            user_query, enhanced_intent, new_sql, new_eval, iteration + 1
        )
```

### Evaluation Loop Example

**Scenario:** Query about "best contact time" (from Example 3)

```
Iteration 1:
  SQL: SELECT month, COUNT(*) FROM customers GROUP BY month
  Score: 4.2/10
  Issue: Too simplistic, missing key dimensions
  → RETRY

Iteration 2:
  Improvements:
    - Added duration analysis
    - Added day-of-month period
    - Calculated success rate (not just count)
    - Added statistical significance filter
  SQL: SELECT month, period, duration_range, success_rate FROM ...
  Score: 8.5/10
  → PASS ✓
```

### Retry Strategy Details

**What Changes Between Iterations:**

1. **RAG Search Refinement**
   - First try: General search
   - Retry: More specific, include failure context
   - Example: "contact timing" → "multi-dimensional time analysis success rate"

2. **Intent Enhancement**
   - First try: User intent as stated
   - Retry: Enriched with domain knowledge
   - Example: "best time" → "optimize contact timing across month, day, duration"

3. **SQL Generation**
   - First try: Direct generation
   - Retry: Use RAG patterns + avoid previous mistakes
   - Example: Add HAVING clause for statistical significance

4. **Context Expansion**
   - First try: Query in isolation
   - Retry: Include schema context, data distributions
   - Example: Realize duration is important after seeing column list

### When to Ask User (Last Resort)

After MAX_RETRIES (3) iterations, if still failing:

```python
def ask_user_for_clarification(query, iteration_history):
    """
    When evaluation loop exhausts retries, ask user for help.
    """

    message = f"""
    I've tried {len(iteration_history)} different approaches to answer:
    "{query}"

    But I'm not confident in the results. Here's what I attempted:

    {format_iteration_history(iteration_history)}

    To help me give you accurate results, could you clarify:
    1. {generate_clarifying_question_1(iteration_history)}
    2. {generate_clarifying_question_2(iteration_history)}

    Or, if you'd like to see my best attempt so far, I can show you
    Iteration {best_iteration} which scored {best_score}/10.
    """

    return {
        "status": "needs_user_input",
        "message": message,
        "best_attempt": get_best_iteration(iteration_history)
    }
```

---

## Schema Agent Architecture

### Two Query Types: INJECTION vs OUTPUT

The Schema Agent handles a critical distinction in query types:

**INJECTION Queries:**
- User provides data to be loaded
- System must infer schema, create tables, load data
- Examples: "Load this CSV", "I have new customer data"

**OUTPUT Queries:**
- User requests analysis of existing data
- System queries pre-loaded tables
- Examples: "Show me customers", "What's the trend?"

### Routing Logic

```python
def route_query(intent_output):
    """
    Determine which agent/path to use based on intent.
    """

    if intent_output["query_type"] == "INJECTION":
        # User wants to load data
        # Step 3A: Route to Schema Agent
        schema_result = schema_agent.handle_injection(intent_output)

        # Step 3B: THEN do RAG Mapping (critical!)
        rag_mapping = register_new_schema_in_rag(schema_result)

        return {
            "schema_result": schema_result,
            "rag_mapping": rag_mapping,
            "ready_for_queries": True
        }

    elif intent_output["query_type"] == "OUTPUT":
        # User wants to query data
        # Step 3: Do RAG Mapping BEFORE SQL generation
        rag_patterns = search_rag(intent_output)

        return sql_agent.handle_output_query(
            intent_output,
            rag_patterns=rag_patterns
        )

    else:
        # Unclear - ask Intent Agent to clarify
        return intent_agent.ask_clarification()
```

### Schema Agent INJECTION Flow

```
User: "I have marketing data from Q2, here's the file: q2_data.csv"
    ↓
Intent Agent: query_type = "INJECTION"
    ↓
STEP 3A: Route to Schema Agent
    ↓
┌──────────────────────────────────────────────────────┐
│ STEP 3B: Schema Agent INJECTION Pipeline            │
├──────────────────────────────────────────────────────┤
│                                                      │
│ 1. File Analysis                                     │
│    - Read file (CSV, JSON, Excel)                   │
│    - Parse header/columns                           │
│    - Sample data (first 1000 rows)                  │
│    - Detect encoding                                │
│                                                      │
│ 2. Schema Inference                                  │
│    - Infer data types per column                    │
│    - Detect nullable columns                        │
│    - Identify potential primary keys                │
│    - Suggest indexes                                │
│    - Check for duplicates                           │
│                                                      │
│ 3. Schema Generation                                 │
│    - Generate CREATE SCHEMA statement               │
│    - Generate CREATE TABLE statement                │
│    - Generate CREATE INDEX statements               │
│    - Validate DDL syntax                            │
│                                                      │
│ 4. User Confirmation (Optional)                      │
│    - Show proposed schema to user                   │
│    - Ask for approval or modifications              │
│    - Adjust based on feedback                       │
│                                                      │
│ 5. Schema Creation                                   │
│    - Execute CREATE SCHEMA                          │
│    - Execute CREATE TABLE                           │
│    - Execute CREATE INDEX                           │
│    - Verify creation                                │
│                                                      │
│ 6. Data Loading                                      │
│    - Batch insert (chunks of 1000 rows)             │
│    - Validate data integrity                        │
│    - Handle errors (skip/log bad rows)              │
│    - Track progress                                 │
│                                                      │
│ 7. Post-Load Validation                              │
│    - Count rows loaded vs source                    │
│    - Check for null violations                      │
│    - Verify index creation                          │
│    - Run sample queries                             │
│                                                      │
│ 8. Dolt Commit                                       │
│    - Create version control commit                  │
│    - Message: "Loaded {schema}.{table}: {rows} rows"│
│    - Tag with timestamp                             │
│                                                      │
│ 9. Update Semantic Model                             │
│    - Register new schema in system                  │
│    - Add table descriptions                         │
│    - Update available_tables list                   │
│                                                      │
│ 10. Response to User                                 │
│     - Confirm successful load                       │
│     - Provide summary statistics                    │
│     - Suggest example queries                       │
│                                                      │
└──────────────────────────────────────────────────────┘
    ↓
┌──────────────────────────────────────────────────────┐
│ STEP 3C: RAG Mapping (AFTER Schema Agent)           │
├──────────────────────────────────────────────────────┤
│                                                      │
│ 1. Register New Schema                               │
│    - Add to system's available_schemas list         │
│    - Create semantic model                          │
│    - Update SQL Agent context                       │
│                                                      │
│ 2. Search RAG for Similar Patterns                   │
│    - Find similar injection operations              │
│    - Retrieve schema patterns                       │
│    - Learn from past data loads                     │
│                                                      │
│ 3. Update Knowledge Base                             │
│    - Save schema structure to RAG                   │
│    - Save column mappings                           │
│    - Save data statistics                           │
│                                                      │
│ 4. Prepare for Future Queries                        │
│    - System now aware of new data source            │
│    - Enable semantic search on new schema           │
│    - Ready for OUTPUT queries                       │
│                                                      │
│ Output:                                              │
│   - new_schema: "marketing_q2"                      │
│   - available_for_queries: true                     │
│   - rag_registered: true                            │
│   - ready_for_step_4: true                          │
│                                                      │
└──────────────────────────────────────────────────────┘
    ↓
Proceed to STEP 4: Judge Evaluation
```

### Schema Inference Algorithm

```python
def infer_schema(data_sample, column_names):
    """
    Infer SQL data types from data samples.
    """

    schema = []

    for col in column_names:
        values = data_sample[col].dropna()  # Remove nulls

        # Type detection hierarchy
        if is_integer(values):
            data_type = "INTEGER" if values.max() < 2147483647 else "BIGINT"

        elif is_decimal(values):
            precision, scale = detect_precision_scale(values)
            data_type = f"DECIMAL({precision},{scale})"

        elif is_date(values):
            data_type = "DATE"

        elif is_timestamp(values):
            data_type = "TIMESTAMP"

        elif is_boolean(values):
            data_type = "BOOLEAN"

        elif is_email(values):
            data_type = "VARCHAR(255)"
            add_constraint = "UNIQUE"

        elif is_categorical(values, max_cardinality=50):
            max_length = values.str.len().max()
            data_type = f"VARCHAR({max_length + 10})"
            recommend_index = True

        else:
            # Default: TEXT for long strings
            max_length = values.str.len().max()
            if max_length < 255:
                data_type = f"VARCHAR({max_length + 10})"
            else:
                data_type = "TEXT"

        # Check if column should be nullable
        null_pct = data_sample[col].isna().sum() / len(data_sample)
        nullable = null_pct > 0.01  # >1% nulls

        schema.append({
            "name": col,
            "type": data_type,
            "nullable": nullable,
            "recommend_index": recommend_index if 'recommend_index' in locals() else False
        })

    return schema
```

### Schema Agent (Current Implementation for Testing)

For `marketing-data.csv`, we create a simple loader:

```python
# datasets/marketing/load_marketing_data.py

import pandas as pd
from sqlalchemy import create_engine
from core.config import settings

def load_marketing_data():
    """
    Load marketing-data.csv into Doltgres.

    This is the manual implementation for testing.
    Later, Schema Agent will do this automatically.
    """

    # Read CSV
    df = pd.read_csv('marketing-data.csv')

    # Convert yes/no to boolean
    bool_columns = ['default', 'housing', 'loan', 'is_success']
    for col in bool_columns:
        df[col] = df[col].map({'yes': True, 'no': False})

    # Create engine
    engine = create_engine(settings.DB_URL)

    # Create schema
    with engine.begin() as conn:
        conn.execute("CREATE SCHEMA IF NOT EXISTS marketing;")

    # Load data
    df.to_sql(
        'customers',
        engine,
        schema='marketing',
        if_exists='replace',
        index=False,
        method='multi',
        chunksize=1000
    )

    # Create indexes
    with engine.begin() as conn:
        conn.execute("CREATE INDEX IF NOT EXISTS idx_age ON marketing.customers(age);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_job ON marketing.customers(job);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_is_success ON marketing.customers(is_success);")

    # Dolt commit
    with engine.begin() as conn:
        conn.execute("""
            CALL dolt_commit('-am', 'Loaded marketing campaign data - {} rows');
        """.format(len(df)))

    print(f"✓ Loaded {len(df)} rows into marketing.customers")
    return len(df)
```

---

## Complete Flow Summary

### OUTPUT Query Flow (Standard)

```
Step 1: User Query → "Show me customers from California"
Step 2: Intent Agent → query_type = "OUTPUT", confidence = 0.95
Step 3: RAG Mapping
  ├─ Search RAG for similar queries
  ├─ Find patterns
  └─ Map to data source (customers table)
Step 4A: Generate SQL
Step 4B: Judge Evaluation → score = 8.5/10
Step 4C: Decision → PASS
Step 5: Output & Save to RAG
```

### INJECTION Query Flow (Corrected)

```
Step 1: User Query → "Load marketing-q2.csv"
Step 2: Intent Agent → query_type = "INJECTION", confidence = 0.98
Step 3A: Route to Schema Agent
Step 3B: Schema Agent Execution
  ├─ Analyze CSV
  ├─ Generate schema
  ├─ Create tables
  ├─ Load data (50,000 rows)
  └─ Dolt commit
Step 3C: RAG Mapping (AFTER Schema Agent!)  ← CRITICAL!
  ├─ Register new schema in system
  ├─ Search RAG for similar injection patterns
  ├─ Update available_schemas list
  ├─ Save schema to RAG KB
  └─ Prepare for future queries
Step 4A: Judge Evaluation → Validate schema quality
Step 4B: Decision → PASS
Step 5: Output → "Schema loaded, ready for queries"
```

**Key Difference:** INJECTION queries do RAG Mapping AFTER Schema Agent completes, not before!

**Why This Matters:**
1. System needs to know about new schema before it can be queried
2. RAG must register new data source for future OUTPUT queries
3. Schema information stored in KB for pattern learning
4. Next query: "Show Q2 customers" → System knows marketing_q2 exists!

---

## Query Type Classification

### INJECTION vs OUTPUT Detection

**Intent Agent's Classification Logic:**

```python
def classify_query_type(user_query):
    """
    Classify whether query is INJECTION or OUTPUT.
    """

    # INJECTION keywords
    injection_keywords = [
        "load", "inject", "upload", "import", "add data",
        "new dataset", "ingest", "insert", "i have data",
        "here's the file", "attached file"
    ]

    # OUTPUT keywords
    output_keywords = [
        "show", "display", "get", "find", "list", "what",
        "how many", "analyze", "report", "trend", "average",
        "total", "count", "summarize"
    ]

    query_lower = user_query.lower()

    # Check for file attachments
    if has_attachment(user_query):
        return "INJECTION"

    # Check for injection keywords
    injection_score = sum(1 for kw in injection_keywords if kw in query_lower)
    output_score = sum(1 for kw in output_keywords if kw in query_lower)

    if injection_score > output_score:
        return "INJECTION"
    elif output_score > injection_score:
        return "OUTPUT"
    else:
        # Ambiguous - need to ask
        return "UNCLEAR"
```

**Examples:**

| Query | Type | Reasoning |
|-------|------|-----------|
| "Load this CSV file with customer data" | INJECTION | "load" keyword + data source |
| "I have Q2 marketing results to upload" | INJECTION | "upload" keyword + new data |
| "Show me customers from California" | OUTPUT | "show" keyword + query intent |
| "What's the average purchase amount?" | OUTPUT | "what" + "average" = analysis query |
| "Import sales data and show me trends" | BOTH | Contains both injection and output - agent splits into 2 steps |
| "Analyze the data" | UNCLEAR | Too vague - ask user |

---

## Technical Implementation Components

### File Structure

```
agents/
├── sql/
│   ├── sql_agent.py              # Main SQL Agent (orchestrator)
│   ├── intent_agent.py           # NEW: Intent detection agent
│   ├── schema_agent.py           # NEW: Schema inference agent
│   └── judge_agent.py            # NEW: Evaluation agent
│
├── evaluation/
│   ├── __init__.py
│   ├── criteria.py               # Evaluation criteria definitions
│   ├── loop.py                   # Evaluation loop logic
│   └── metrics.py                # Scoring functions
│
core/
├── orchestrator.py               # NEW: Multi-agent coordinator
├── query_classifier.py           # NEW: INJECTION vs OUTPUT
└── schema_inference.py           # NEW: Schema detection from data

datasets/
├── marketing/
│   ├── __init__.py
│   ├── schema.py                 # Marketing schema definition
│   ├── load_marketing_data.py   # Data loader for testing
│   └── semantic_model.py         # Semantic descriptions

tools/
└── schema_tools.py               # NEW: Schema generation tools
```

### Key Classes

**1. DxQLOrchestrator**

```python
# core/orchestrator.py

class DxQLOrchestrator:
    """
    Main orchestrator for multi-agent SQL system.
    Coordinates Intent, Schema, and Judge agents.
    """

    def __init__(self):
        self.intent_agent = create_intent_agent()
        self.schema_agent = create_schema_agent()
        self.judge_agent = create_judge_agent()
        self.sql_agent = create_sql_agent()  # Existing
        self.judge_eval = create_judge_evaluation()

    async def process_query(self, user_query: str, session_id: str) -> dict:
        """
        Main entry point - orchestrates entire flow.
        """

        # STEP 1: Receive query
        logger.info(f"Processing query: {user_query}")

        # STEP 2: Intent detection
        intent_result = await self.intent_agent.arun(user_query)

        # If unclear, return clarification questions
        if intent_result["confidence"] < 0.7:
            return {
                "status": "needs_clarification",
                "questions": intent_result["clarifications"]
            }

        # STEP 3: Route based on query type
        if intent_result["query_type"] == "INJECTION":
            # STEP 3A: Route to Schema Agent
            schema_result = await self.handle_injection(intent_result)

            # STEP 3C: RAG Mapping AFTER Schema Agent completes
            rag_mapping = await self.register_schema_in_rag(schema_result)

            # Combine results
            return {**schema_result, "rag_mapping": rag_mapping}

        elif intent_result["query_type"] == "OUTPUT":
            # STEP 3: RAG Mapping BEFORE SQL generation
            return await self.handle_output_query(intent_result, user_query)

        else:
            return {"error": "Unable to classify query type"}

    async def register_schema_in_rag(self, schema_result: dict) -> dict:
        """
        Register newly created schema in RAG system.
        Called AFTER Schema Agent completes injection.
        """
        logger.info(f"Registering schema in RAG: {schema_result['schema_name']}")

        # 1. Add to available schemas
        await self.update_available_schemas(schema_result)

        # 2. Search RAG for similar schemas
        similar_patterns = await self.search_rag({
            "query": f"schema injection {schema_result['schema_name']}",
            "type": "schema_pattern"
        })

        # 3. Save schema info to RAG KB
        await self.save_schema_to_rag({
            "schema": schema_result["schema_name"],
            "table": schema_result["table_name"],
            "columns": schema_result["columns"],
            "row_count": schema_result["rows_loaded"],
            "patterns": similar_patterns
        })

        # 4. Update semantic model
        await self.update_semantic_model(schema_result)

        return {
            "registered": True,
            "available_for_queries": True,
            "similar_patterns": len(similar_patterns)
        }

    async def handle_output_query(self, intent_result, user_query):
        """
        Handle OUTPUT queries (normal SQL execution).
        """

        # STEP 3: Search RAG
        rag_patterns = await self.search_rag(intent_result)

        # STEP 4A: Generate SQL
        sql_context = {
            "intent": intent_result,
            "rag_patterns": rag_patterns
        }
        sql_result = await self.sql_agent.arun(user_query, context=sql_context)

        # STEP 4B: Evaluate
        eval_result = await self.judge_eval.arun(
            input={"query": user_query, "intent": intent_result},
            output=sql_result
        )

        # STEP 4C: Decision
        if eval_result["score"] >= 7.0:
            # STEP 5: Save and return
            await self.save_to_rag(sql_result, eval_result)
            return sql_result

        else:
            # Evaluation loop
            return await self.evaluation_loop(
                user_query, intent_result, sql_result, eval_result
            )

    async def evaluation_loop(self, query, intent, sql_result, eval_result, iteration=1):
        """
        Retry logic for low-confidence queries.
        """

        if iteration > 3:
            return await self.ask_user_for_help(query, iteration_history)

        # Retry with improvements
        better_patterns = await self.search_rag_deeper(intent, sql_result)
        enhanced_intent = await self.re_analyze_intent(intent, better_patterns)

        new_sql_result = await self.sql_agent.arun(
            query,
            context={
                "intent": enhanced_intent,
                "rag_patterns": better_patterns,
                "avoid": sql_result["sql"]  # Don't repeat
            }
        )

        new_eval = await self.judge_eval.arun(
            input={"query": query, "intent": enhanced_intent},
            output=new_sql_result
        )

        if new_eval["score"] >= 7.0:
            await self.save_to_rag(new_sql_result, new_eval)
            return new_sql_result
        else:
            return await self.evaluation_loop(
                query, enhanced_intent, new_sql_result, new_eval, iteration + 1
            )
```

**2. IntentAgent**

```python
# agents/sql/intent_agent.py

from agno import Agent

def create_intent_agent() -> Agent:
    """Create Intent Agent for query classification."""

    return Agent(
        name="Intent Clarification Agent",
        model="gpt-4",
        instructions=INTENT_AGENT_INSTRUCTIONS,
        tools=[ask_clarifying_question],
        response_model=IntentOutput
    )

INTENT_AGENT_INSTRUCTIONS = """
[Full instructions from Agent Specifications section]
"""

class IntentOutput(BaseModel):
    intent: str
    query_type: Literal["INJECTION", "OUTPUT", "UNCLEAR"]
    entities: dict
    confidence: float
    clarifications: Optional[list[str]] = None
```

**3. JudgeEvaluation**

```python
# agents/evaluation/criteria.py

from agno.evals import AgentAsJudgeEval

def create_judge_evaluation() -> AgentAsJudgeEval:
    """Create Judge evaluation with Agno's framework."""

    return AgentAsJudgeEval(
        criteria=SQL_QUALITY_CRITERIA,
        scoring_strategy="numeric",
        threshold=7.0,
        evaluator_agent=create_judge_agent(),
        on_fail=handle_low_confidence,
        additional_guidelines=MARKETING_DOMAIN_GUIDELINES
    )

SQL_QUALITY_CRITERIA = """
[Full criteria from Agent Specifications section]
"""
```

---

## Research & Industry Best Practices

### Multi-Agent Orchestration Patterns (2026)

Based on research from industry leaders, three main patterns emerge for multi-agent systems:

**1. Routing/Dispatcher Pattern** ([Google ADK](https://developers.googleblog.com/developers-guide-to-multi-agent-patterns-in-adk/), [AWS Agent Squad](https://github.com/awslabs/agent-squad))
- Central intelligent agent acts as dispatcher
- Analyzes user intent and routes to specialist agent
- **Our Implementation:** Main SQL Agent routes to Intent → Schema → Judge

**2. Sequential Pattern** ([IBM LangChain Tutorial](https://www.ibm.com/think/tutorials/llm-agent-orchestration-with-langchain-and-granite))
- Agents execute in predefined order
- Output of one becomes input to next
- **Our Implementation:** Steps 1-5 follow sequential flow

**3. Evaluation Pattern** ([Multi-Agent RAG Framework](https://www.mdpi.com/2073-431X/14/12/525))
- Specialized agent evaluates outputs of other agents
- Iterative refinement through feedback loops
- **Our Implementation:** Judge Agent evaluates SQL Agent output

### Intent Recognition Best Practices

Research on [intent recognition in multi-agent systems](https://gist.github.com/mkbctrl/a35764e99fe0c8e8c00b2358f55cd7fa) suggests:
- Use dedicated classifier agent rather than general-purpose LLM
- Implement confidence thresholding (we use 0.7)
- Ask clarifying questions when ambiguous
- Maintain conversation context for multi-turn clarification

### SQL Evaluation Metrics (2026)

According to [Text-to-SQL accuracy research](https://research.aimultiple.com/text-to-sql/) and [QueryCraft evaluation framework](https://medium.com/towards-generative-ai/querycraft-evaluation-framework-for-nl2sql-generation-8c5f461e7b05):

**Key Metrics:**
1. **Execution Accuracy** - Does query run without errors?
2. **Semantic Equivalence** - Do results match golden query?
3. **Schema Alignment** - Are table/column selections correct?
4. **Efficiency** - Is query optimized?

**Common Error Types** ([TinyBird LLM SQL Study](https://www.tinybird.co/blog/which-llm-writes-the-best-sql)):
- Faulty joins (most common)
- Aggregation mistakes
- Missing filters
- Syntax errors

**Our Approach:** Five-dimensional evaluation (syntactic, semantic, quality, efficiency, completeness) addresses all these concerns.

### Schema Inference Research

[SNAILS benchmark](https://dl.acm.org/doi/10.1145/3709727) explores schema identifier naturalness impact on LLM-based SQL generation. Key findings:
- Natural column names improve accuracy by ~15%
- Schema context is critical for complex queries
- Multi-table queries benefit most from explicit schema

**Our Implementation:** Schema Agent generates natural, descriptive column names and provides rich context to SQL Agent.

---

## Implementation Phases

### Phase 1: Core Infrastructure (Week 1-2)

**Goal:** Set up multi-agent orchestration with basic functionality

**Tasks:**
1. Create `DxQLOrchestrator` class
2. Implement Intent Agent (basic classification)
3. Integrate with existing SQL Agent
4. Add session management
5. Load marketing-data.csv manually

**Deliverables:**
- Intent detection working (INJECTION vs OUTPUT)
- Routing logic functional
- Marketing data loaded in Doltgres
- Basic end-to-end flow

**Success Criteria:**
- Can classify query types with >80% accuracy
- Can route to correct agent based on type
- Marketing dataset queryable

---

### Phase 2: Judge Agent & Evaluation (Week 3)

**Goal:** Implement LLM-based evaluation with Agno's agent-as-judge

**Tasks:**
1. Define evaluation criteria (5 dimensions)
2. Create Judge Agent with Agno
3. Implement `AgentAsJudgeEval` integration
4. Build scoring logic
5. Test with marketing queries

**Deliverables:**
- Judge Agent evaluating SQL quality
- Confidence scores (1-10) calculated
- Evaluation results stored
- Metrics dashboard

**Success Criteria:**
- Judge correctly identifies bad SQL (score < 7)
- Judge gives high scores (8-10) to good SQL
- Evaluation takes < 2 seconds

---

### Phase 3: Evaluation Loop (Week 4)

**Goal:** Implement retry logic with RAG-enhanced improvement

**Tasks:**
1. Build evaluation loop function
2. Implement RAG search refinement
3. Add intent re-analysis
4. Create SQL comparison logic
5. Add user clarification fallback

**Deliverables:**
- Evaluation loop with max 3 retries
- RAG search integrated in retry
- User clarification for failures
- Loop metrics tracking

**Success Criteria:**
- 70%+ of low-confidence queries improve on retry
- Loop completes in < 10 seconds
- User clarification triggers correctly

---

### Phase 4: Schema Agent Architecture (Week 5)

**Goal:** Design and implement basic schema inference

**Tasks:**
1. Build CSV analysis pipeline
2. Implement type inference algorithm
3. Generate DDL statements
4. Create data loading logic
5. Add Dolt commit integration

**Deliverables:**
- Schema Agent (basic version)
- Can analyze CSV files
- Generates CREATE TABLE statements
- Loads data into Doltgres

**Success Criteria:**
- Correctly infers types for 90%+ columns
- Generates valid DDL
- Loads data without errors

---

### Phase 5: End-to-End Testing (Week 6)

**Goal:** Test full system with real queries and refine

**Tasks:**
1. Create test suite (50+ queries)
2. Test all query types
3. Measure evaluation loop effectiveness
4. Optimize performance
5. Fix bugs and edge cases

**Deliverables:**
- Comprehensive test suite
- Performance benchmarks
- Bug fixes
- Documentation updates

**Success Criteria:**
- 85%+ query success rate
- <5 second average response time
- <10% queries need clarification

---

### Phase 6: Production Readiness (Week 7-8)

**Goal:** Polish, optimize, and prepare for deployment

**Tasks:**
1. Add error handling
2. Implement logging and monitoring
3. Create admin dashboard
4. Write user documentation
5. Deploy to staging environment

**Deliverables:**
- Production-ready system
- Monitoring dashboard
- User guide
- API documentation

**Success Criteria:**
- System stable under load
- Clear monitoring metrics
- Users can self-serve

---

## Success Metrics

### System-Level Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| **Query Success Rate** | 85%+ | % of queries that complete successfully |
| **Intent Classification Accuracy** | 90%+ | % of correct INJECTION/OUTPUT classifications |
| **Judge Evaluation Accuracy** | 80%+ | % agreement with human expert evaluation |
| **Avg Response Time** | <5s | Time from query to result |
| **Evaluation Loop Improvement Rate** | 70%+ | % of low-confidence queries that improve on retry |
| **RAG Knowledge Growth** | 10+ queries/day | New queries saved to knowledge base |
| **User Satisfaction** | 4.2+/5.0 | User rating of answer quality |

### Agent-Specific Metrics

**Intent Agent:**
- Confidence score distribution (target: 80% high confidence)
- Clarification rate (target: <15% need clarification)
- Classification latency (target: <500ms)

**Schema Agent:**
- Type inference accuracy (target: 90%+)
- DDL generation success rate (target: 95%+)
- Data load error rate (target: <1%)

**Judge Agent:**
- Evaluation consistency (target: 85%+ agreement on re-evaluation)
- False positive rate (target: <10% - approving bad SQL)
- False negative rate (target: <5% - rejecting good SQL)

### Business Metrics

- **Time to Insight:** Average time from question to actionable answer
- **Self-Service Rate:** % of queries answered without human intervention
- **Knowledge Accumulation:** Growth rate of RAG knowledge base
- **Query Complexity:** Average query complexity over time (should increase as system learns)

---

## References & Sources

### Multi-Agent Orchestration
- [LLM Orchestration in 2026: Top 12 frameworks and 10 gateways](https://research.aimultiple.com/llm-orchestration/)
- [Developer's guide to multi-agent patterns in ADK - Google Developers Blog](https://developers.googleblog.com/developers-guide-to-multi-agent-patterns-in-adk/)
- [LLM Agent Orchestration: A Step by Step Guide | IBM](https://www.ibm.com/think/tutorials/llm-agent-orchestration-with-langchain-and-granite/)
- [GitHub - awslabs/agent-squad: Flexible and powerful framework for managing multiple AI agents](https://github.com/awslabs/agent-squad)
- [Multi-Agent RAG Framework for Entity Resolution](https://www.mdpi.com/2073-431X/14/12/525)

### Intent Classification
- [Intent Recognition and Auto-Routing in Multi-Agent Systems](https://gist.github.com/mkbctrl/a35764e99fe0c8e8c00b2358f55cd7fa)

### SQL Evaluation & Text-to-SQL
- [Text-to-SQL: Comparison of LLM Accuracy in 2026](https://research.aimultiple.com/text-to-sql/)
- [QueryCraft: Evaluation Framework for Text-To-SQL Generation](https://medium.com/towards-generative-ai/querycraft-evaluation-framework-for-nl2sql-generation-8c5f461e7b05)
- [Defog AI: Open-sourcing SQLEval evaluation framework](https://defog.ai/blog/open-sourcing-sqleval/)
- [Which LLM writes the best analytical SQL? - TinyBird](https://www.tinybird.co/blog/which-llm-writes-the-best-sql)
- [We graded 19 LLMs on SQL - TinyBird](https://www.tinybird.co/blog/we-graded-19-llms-on-sql-you-graded-us)

### Schema Inference
- [SNAILS: Schema Naming Assessments for Improved LLM-Based SQL Inference](https://dl.acm.org/doi/10.1145/3709727)
- [MR-SQL: Multi-level Retrieval Enhances Inference for LLM in Text-to-SQL](https://link.springer.com/chapter/10.1007/978-981-95-3830-0_27)

### Agno Framework
- [Agno Agent-as-Judge Documentation](https://docs.agno.com/evals/agent-as-judge/overview)

---

## Appendix: Example Query Test Suite

### Test Set 1: Simple OUTPUT Queries

1. "Show me all customers"
2. "How many customers do we have?"
3. "List customers over 50 years old"
4. "What's the average account balance?"
5. "Show me customers with housing loans"

### Test Set 2: Complex OUTPUT Queries

6. "What's the success rate by job type?"
7. "Show me campaign performance by month"
8. "Which age group has the highest conversion rate?"
9. "What's the average call duration for successful campaigns?"
10. "Compare success rates between married and single customers"

### Test Set 3: Ambiguous Queries (Need Clarification)

11. "Give me the analysis"
12. "Show me the trends"
13. "What about the data?"
14. "Tell me about customers"
15. "Analyze performance"

### Test Set 4: INJECTION Queries

16. "Load this CSV file with Q2 data"
17. "I have new customer data to upload"
18. "Inject the attached marketing results"
19. "Import Q1 2026 campaign data"
20. "Add this dataset to the system"

### Test Set 5: Edge Cases

21. "Show me customers from a country that doesn't exist"
22. "What's the success rate for age 999?" (invalid data)
23. "Give me -10 customers" (nonsensical)
24. "Show me customers * orders * products" (ambiguous join)
25. "What's the average of is_success?" (type mismatch)

---

**Document Version:** 1.0
**Date:** 2026-02-05
**Status:** Architecture & Research Complete - Ready for Implementation
**Next Step:** Phase 1 Implementation Planning
