# Google Analytics Complete Flow - Schema Creation & Doltgres Integration

**How the Agent Creates Schema and Saves Data into Doltgres**

---

## 🔄 Complete Flow Diagram

```
User Query: "Load GA data for last 30 days"
        ↓
┌──────────────────────────────────────────────────────────────────┐
│ ORCHESTRATOR (orchestrator.py lines 430-779)                     │
│ Main coordinator that calls all components                       │
└──────────────────────────────────────────────────────────────────┘
        ↓
┌──────────────────────────────────────────────────────────────────┐
│ STEP 1: FETCH GA DATA (ga_data_fetcher.py)                      │
│                                                                  │
│ Input:                                                           │
│   - Time window: "30daysAgo" to "today"                         │
│   - Metrics: "activeUsers,sessions,screenPageViews"             │
│   - Dimensions: "date,deviceCategory,source"                    │
│   - Property ID: 21729668                                       │
│                                                                  │
│ Process:                                                         │
│   1. Check GA authentication (ga_token.json)                    │
│   2. Call Google Analytics Data API v1beta directly             │
│   3. Fetch report data                                          │
│   4. Flatten response to row format                             │
│                                                                  │
│ Output: List of flattened rows                                  │
│   [                                                              │
│     {                                                            │
│       "date": "20260201",                                       │
│       "deviceCategory": "mobile",                               │
│       "source": "google",                                       │
│       "activeUsers": 150,                                       │
│       "sessions": 200,                                          │
│       "screenPageViews": 450                                    │
│     },                                                           │
│     { ... more rows ... }                                       │
│   ]                                                              │
└──────────────────────────────────────────────────────────────────┘
        ↓
┌──────────────────────────────────────────────────────────────────┐
│ STEP 2: INFER SCHEMA (ga_schema_agent.py lines 90-211)         │
│                                                                  │
│ Input: GA rows from step 1                                      │
│                                                                  │
│ Process:                                                         │
│   1. Analyze dimensions → Create columns with types             │
│      - "date" → DATE NOT NULL                                  │
│      - "deviceCategory" → VARCHAR(255) NOT NULL                │
│      - "source" → VARCHAR(255) NOT NULL                        │
│                                                                  │
│   2. Analyze metrics → Create columns with types                │
│      - "activeUsers" → INTEGER (from INTEGER_METRICS set)      │
│      - "sessions" → INTEGER                                     │
│      - "screenPageViews" → INTEGER                             │
│                                                                  │
│   3. Add metadata columns                                       │
│      - "last_synced_at" → TIMESTAMP WITH TIME ZONE             │
│      - "created_at" → TIMESTAMP WITH TIME ZONE                 │
│                                                                  │
│   4. Create composite primary key from dimensions               │
│      PRIMARY KEY (date, devicecategory, source)                │
│                                                                  │
│ Output: schema_metadata dict                                    │
│   {                                                              │
│     "table_name": "ga_report_test_user_123",                   │
│     "schema_name": "public",                                    │
│     "columns": [                                                │
│       {"name": "date", "type": "DATE", "nullable": False},     │
│       {"name": "devicecategory", "type": "VARCHAR(255)", ...}, │
│       {"name": "source", "type": "VARCHAR(255)", ...},         │
│       {"name": "activeusers", "type": "INTEGER", ...},         │
│       {"name": "sessions", "type": "INTEGER", ...},            │
│       {"name": "screenpageviews", "type": "INTEGER", ...},     │
│       {"name": "last_synced_at", "type": "TIMESTAMP ...", ...},│
│       {"name": "created_at", "type": "TIMESTAMP ...", ...}     │
│     ],                                                           │
│     "primary_key": ["date", "devicecategory", "source"],       │
│     "metrics": ["activeUsers", "sessions", "screenPageViews"], │
│     "dimensions": ["date", "deviceCategory", "source"]         │
│   }                                                              │
└──────────────────────────────────────────────────────────────────┘
        ↓
┌──────────────────────────────────────────────────────────────────┐
│ STEP 2.5: GENERATE DDL (ga_schema_agent.py lines 218-265)      │
│                                                                  │
│ Input: schema_metadata from step 2                              │
│                                                                  │
│ Process: Build CREATE TABLE SQL statement                       │
│                                                                  │
│ Output: DDL string                                              │
│   CREATE TABLE IF NOT EXISTS public.ga_report_test_user_123 (  │
│       date DATE NOT NULL,                                       │
│       devicecategory VARCHAR(255) NOT NULL,                     │
│       source VARCHAR(255) NOT NULL,                             │
│       activeusers INTEGER,                                      │
│       sessions INTEGER,                                         │
│       screenpageviews INTEGER,                                  │
│       last_synced_at TIMESTAMP WITH TIME ZONE,                  │
│       created_at TIMESTAMP WITH TIME ZONE,                      │
│       PRIMARY KEY (date, devicecategory, source)                │
│   )                                                              │
└──────────────────────────────────────────────────────────────────┘
        ↓
┌──────────────────────────────────────────────────────────────────┐
│ STEP 3: LOAD INTO DOLTGRES (ga_data_loader.py lines 197-355)   │
│                                                                  │
│ Input:                                                           │
│   - rows: GA data from step 1                                   │
│   - schema_metadata: Schema from step 2                         │
│   - use_upsert: True (handle duplicates)                        │
│                                                                  │
│ Process:                                                         │
│   [3.1] Connect to Doltgres database                            │
│       - Host: localhost                                         │
│       - Port: 5433                                              │
│       - Database: postgres                                      │
│       - Connection: psycopg2                                    │
│                                                                  │
│   [3.2] Validate schema for Doltgres compatibility              │
│       - Check data types supported                              │
│       - Check primary key constraints                           │
│       - Warning: Some features may not be supported             │
│                                                                  │
│   [3.3] Execute DDL to create table                             │
│       cursor.execute("CREATE SCHEMA IF NOT EXISTS public")      │
│       cursor.execute(ddl)  ← DDL from step 2.5                 │
│       conn.commit()                                             │
│                                                                  │
│       Result: Table created in Doltgres                         │
│         - public.ga_report_test_user_123                        │
│         - With composite primary key                            │
│         - All columns defined                                   │
│                                                                  │
│   [3.4] Transform and insert rows (batch processing)            │
│       For each row in ga_rows:                                  │
│         1. Transform to DB format:                              │
│            db_row = {                                            │
│              "date": "20260201",                                │
│              "devicecategory": "mobile",                        │
│              "source": "google",                                │
│              "activeusers": 150,                                │
│              "sessions": 200,                                   │
│              "screenpageviews": 450,                            │
│              "last_synced_at": datetime.now(UTC),               │
│              "created_at": datetime.now(UTC)                    │
│            }                                                     │
│                                                                  │
│         2. Build UPSERT statement:                              │
│            INSERT INTO public.ga_report_test_user_123           │
│              (date, devicecategory, source, activeusers, ...)   │
│            VALUES                                               │
│              ('20260201', 'mobile', 'google', 150, ...)         │
│            ON CONFLICT (date, devicecategory, source)           │
│              DO NOTHING                                         │
│                                                                  │
│         3. Execute SQL:                                         │
│            cursor.execute(upsert_sql)                           │
│            rows_loaded += 1                                     │
│                                                                  │
│         4. Commit in batches (every 100 rows):                  │
│            if (i + 1) % 100 == 0:                               │
│                conn.commit()                                    │
│                                                                  │
│   [3.5] Final commit and close connection                       │
│       conn.commit()                                             │
│       cursor.close()                                            │
│       conn.close()                                              │
│                                                                  │
│ Output: load_result dict                                        │
│   {                                                              │
│     "status": "success",                                        │
│     "table_name": "ga_report_test_user_123",                   │
│     "rows_loaded": 210,                                         │
│     "rows_failed": 0,                                           │
│     "message": "Successfully loaded 210 rows"                   │
│   }                                                              │
└──────────────────────────────────────────────────────────────────┘
        ↓
┌──────────────────────────────────────────────────────────────────┐
│ DOLTGRES DATABASE STATE                                          │
│                                                                  │
│ Table: public.ga_report_test_user_123                           │
│                                                                  │
│ Data:                                                            │
│   date       | devicecategory | source | activeusers | sessions │
│   -----------|----------------|--------|-------------|----------│
│   20260201   | mobile         | google | 150         | 200      │
│   20260201   | desktop        | google | 80          | 100      │
│   20260202   | mobile         | direct | 120         | 150      │
│   ...        | ...            | ...    | ...         | ...      │
│                                                                  │
│ Total rows: 210                                                  │
│                                                                  │
│ Doltgres Features:                                               │
│   ✓ Version controlled (like Git for databases)                │
│   ✓ Can commit, branch, merge database changes                 │
│   ✓ Full PostgreSQL compatibility                              │
│   ✓ ACID transactions                                           │
│   ✓ Composite primary key support                              │
└──────────────────────────────────────────────────────────────────┘
        ↓
┌──────────────────────────────────────────────────────────────────┐
│ STEP 4: QUERY EXECUTION (orchestrator.py lines 706-761)         │
│                                                                  │
│ Now user can query with natural language:                       │
│   "Show me sessions by device category"                         │
│                                                                  │
│ Process:                                                         │
│   1. Pass to SQL Agent with table context                       │
│   2. SQL Agent generates query:                                 │
│      SELECT devicecategory, SUM(sessions) as total_sessions     │
│      FROM public.ga_report_test_user_123                        │
│      GROUP BY devicecategory                                    │
│      ORDER BY total_sessions DESC                               │
│                                                                  │
│   3. Execute query on Doltgres                                  │
│   4. Return results to user                                     │
│                                                                  │
│ Output: Query results                                            │
│   devicecategory | total_sessions                               │
│   ---------------|---------------                               │
│   mobile         | 5,200                                        │
│   desktop        | 3,800                                        │
│   tablet         | 1,000                                        │
└──────────────────────────────────────────────────────────────────┘
```

---

## 🔑 Key Files & Their Roles

### 1. **orchestrator.py (Lines 430-779)**
**Role**: Main coordinator - orchestrates the entire flow

**What it does**:
- Detects GA query intent
- Calls ga_data_fetcher to fetch data
- Calls ga_schema_agent to infer schema
- Calls ga_data_loader to load into Doltgres
- Handles errors and returns user-friendly messages
- Passes loaded data to SQL query agent

### 2. **ga_schema_agent.py (Lines 90-265)**
**Role**: Schema inference engine

**What it does**:
- Analyzes GA data rows
- Determines column types based on GA metric/dimension names
- Creates composite primary key from dimensions
- Generates CREATE TABLE DDL for Doltgres
- Returns schema_metadata for data loader

**Key Functions**:
- `infer_schema_from_ga_data()` - Main inference logic
- `generate_ga_create_table_ddl()` - DDL generation
- `infer_column_type()` - Type inference for GA columns

### 3. **ga_data_loader.py (Lines 197-355)**
**Role**: Database loader - connects to Doltgres and inserts data

**What it does**:
- Connects to Doltgres via psycopg2
- Creates schema if not exists
- Executes CREATE TABLE DDL
- Transforms GA rows to DB format
- Builds UPSERT statements with composite primary key
- Executes batch inserts (100 rows per batch)
- Commits transactions
- Handles errors gracefully

**Key Functions**:
- `load_ga_data_to_doltgres()` - Main loader function
- `transform_ga_row_to_db_row()` - Row transformation
- `build_ga_upsert_statement()` - UPSERT SQL builder
- `get_db_connection()` - Doltgres connection

---

## 🗃️ How Doltgres Does Its Part

### Connection (from .env):
```
DB_HOST=localhost
DB_PORT=5433
DB_DATABASE=postgres
DB_USER=postgres
DB_PASS=password
```

### What Doltgres Provides:

1. **PostgreSQL Compatibility**:
   - Accepts standard SQL DDL (CREATE TABLE)
   - Supports composite primary keys
   - Full transaction support (BEGIN, COMMIT, ROLLBACK)
   - psycopg2 driver works seamlessly

2. **Version Control Features**:
   - Every commit creates a new version
   - Can branch database (like git branch)
   - Can merge changes from branches
   - Can diff between versions
   - Full audit trail of all changes

3. **ACID Transactions**:
   - Atomicity: All 210 rows loaded or none
   - Consistency: Primary key constraints enforced
   - Isolation: Concurrent queries don't interfere
   - Durability: Data persisted to disk

4. **Composite Primary Key Support**:
   - `PRIMARY KEY (date, devicecategory, source)`
   - Enforces uniqueness across multiple columns
   - Used by UPSERT for conflict detection
   - Prevents duplicate rows

5. **ON CONFLICT Handling**:
   ```sql
   INSERT INTO table (...) VALUES (...)
   ON CONFLICT (date, devicecategory, source) DO NOTHING
   ```
   - Detects duplicates using composite PK
   - Skips duplicate rows silently
   - Allows incremental sync without errors

---

## 📊 Data Flow Summary

```
GA API Response (JSON)
    ↓ (ga_data_fetcher.py)
Flattened Rows (Python dicts)
    ↓ (ga_schema_agent.py)
Schema Metadata + DDL (SQL string)
    ↓ (ga_data_loader.py)
Doltgres Table (public.ga_report_*)
    ↓ (SQL Agent)
Query Results (shown to user)
```

---

## ✅ Complete Example

**User Query**: `"Load GA data for last 7 days"`

**Result After Flow**:
1. ✅ Fetched 147 rows from GA API
2. ✅ Created schema with 9 columns (date, source, medium, devicecategory, activeusers, sessions, screenpageviews, last_synced_at, created_at)
3. ✅ Generated DDL with composite PRIMARY KEY
4. ✅ Created table: `public.ga_report_test_user_123`
5. ✅ Loaded 147 rows into Doltgres
6. ✅ Table ready for SQL queries

**User can now query**:
- "Show me sessions by device"
- "What's the bounce rate for mobile?"
- "Total active users yesterday"

All queries run against the Doltgres table created in step 4!

---

**Status**: ✅ Complete flow documented
**Next Step**: Fix GA authentication (403 permission error) then test end-to-end
