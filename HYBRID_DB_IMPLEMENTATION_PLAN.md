# Doltgres + Qdrant Hybrid Database - Full Implementation Plan

## Executive Summary

This plan completes the migration from PostgreSQL+pgvector to Doltgres+Qdrant hybrid system, enabling the SQL Agent to:
1. **Query internal data** (meta_ads, agno_sessions, etc.) from Doltgres with version control
2. **Query external data** (Gmail, Slack) via MCP virtual tables
3. **Learn from both** by saving validated queries to Doltgres + Qdrant hybrid knowledge base
4. **Track history** using Doltgres version control for analytics and insights

---

## Current Architecture

### What Works ✅

1. **Doltgres Database** - Running with real data
   - Container: `doltgres-prod` on port 5433
   - Database: `ai` schema with tables: projects, agno_sessions, agno_traces, sql_agent_knowledge
   - Data: 122 rows across all tables
   - Version control: DOLT_COMMIT, DOLT_LOG working

2. **Qdrant Vector Database** - Running but mostly empty
   - Container: `qdrant-prod` on port 6333
   - Collections: 10 collections created
   - Vectors: Only 3 vectors (dummy constant values, not real embeddings)
   - API: Working with authentication

3. **HybridDBClient** - Fully implemented
   - File: `core/hybrid_db_client.py`
   - Methods: `insert_with_embedding()`, `search_similar()`, `create_dolt_commit()`
   - Links: Doltgres rows to Qdrant vectors via `qdrant_point_id` column

4. **VirtualSQLTools** - Query routing working
   - Routes queries to Doltgres (internal data) or MCP (external data)
   - SQL Agent can query both meta_ads database AND Gmail/Slack
   - Example: `SELECT * FROM agno_sessions` → Doltgres
   - Example: `SELECT * FROM gmail_emails WHERE sender='bob'` → MCP

5. **Project Isolation** - Multi-tenancy working
   - Row-Level Security policies in place
   - Project service handles get_or_create_project, verify_access
   - Fixed to work with Doltgres limitations (no PL/pgSQL functions)

### The Critical Gap ❌

**SQL Agent Knowledge Base Still Uses OLD System**

File: `agents/sql/sql_agent.py` lines 25-35
```python
sql_agent_knowledge = Knowledge(
    name="SQL Agent Knowledge",
    vector_db=PgVector(  # ← OLD POSTGRESQL + PGVECTOR!
        db_url=get_db_url(),  # Points to PostgreSQL, not Doltgres
        table_name="sql_agent_knowledge",
        search_type=SearchType.hybrid,
        embedder=OpenAIEmbedder(...)
    ),
)
```

**Auto-Save Pipeline Saves to Wrong Place**

File: `agents/sql/sql_agent.py` lines 90-95
```python
def save_validated_query(...):
    sql_agent_knowledge.add_content(  # Saves to PgVector, NOT Qdrant!
        name=name,
        text_content=json.dumps(payload),
        reader=TextReader(),
    )
```

**Result:**
- User validates query → Saved to old PostgreSQL table
- Embeddings stored in pgvector extension (not Qdrant)
- No version control tracking
- Qdrant stays empty (only 3 dummy vectors)
- Learning loop broken for hybrid system

---

## Solution Architecture

### Component Design

```
User: "Show me unread emails from Bob"
    ↓
SQL Agent (with Hybrid Knowledge)
├─ Before generating SQL:
│  └─ Search knowledge base via HybridKnowledge.search()
│      ├─ Generate embedding for "unread emails from Bob"
│      ├─ Search Qdrant for similar queries
│      └─ Retrieve matching rows from Doltgres
│
├─ Generate SQL: SELECT * FROM gmail_emails WHERE sender='bob' AND is_unread=true
│
├─ Execute via VirtualSQLTools:
│  └─ Route to MCP (external data)
│
└─ After user validates:
    └─ Save via HybridKnowledge.add_content()
        ├─ Generate embedding via OpenRouter
        ├─ Save to Qdrant (vector)
        ├─ Save to Doltgres (metadata + qdrant_point_id)
        └─ Create Dolt commit: "Saved query: Fetch unread emails"
```

### Key Design Decisions

**1. Create HybridKnowledge Wrapper**
- Implements Agno's VectorDB interface
- Wraps HybridDBClient
- Drop-in replacement for PgVector
- **Why:** Agno's Knowledge framework expects a VectorDB implementation
- **Trade-off:** None - this is the correct approach

**2. Reuse Existing HybridDBClient**
- Don't modify HybridDBClient
- Create adapter layer above it
- **Why:** HybridDBClient is already tested and working
- **Trade-off:** None - separation of concerns

**3. Maintain Agno Knowledge API**
- Keep `sql_agent_knowledge.add_content()` working
- Keep `sql_agent_knowledge.search()` working
- **Why:** Minimal changes to SQL Agent code
- **Trade-off:** None - backward compatibility

**4. Enable Version Control by Default**
- Every knowledge save creates Dolt commit
- Commit message: "Saved query: {name}"
- **Why:** Enables analytics on how knowledge base evolves
- **Trade-off:** Slight performance overhead (~50ms per save)

---

## Implementation Plan

### Phase 1: Create HybridKnowledge Wrapper (Days 1-2)

**Goal:** Make HybridDBClient compatible with Agno's Knowledge framework

**File to Create:** `core/hybrid_knowledge.py` (~300 lines)

**Key Classes:**

```python
class HybridKnowledge:
    """
    Agno Knowledge-compatible wrapper for HybridDBClient.

    Implements the VectorDB interface expected by Agno's Knowledge framework.
    Stores vectors in Qdrant, metadata in Doltgres, with automatic version control.
    """

    def __init__(
        self,
        schema: str,  # "ai"
        table: str,  # "sql_agent_knowledge"
        collection: str,  # "sql_agent_vectors"
        doltgres_url: str,
        qdrant_url: str,
        qdrant_api_key: str,
        embedder: Embedder,  # OpenAIEmbedder via OpenRouter
        auto_commit: bool = True
    ):
        # Initialize HybridDBClient
        self.client = HybridDBClient(
            doltgres_url=doltgres_url,
            qdrant_url=qdrant_url,
            qdrant_api_key=qdrant_api_key,
            auto_commit=auto_commit
        )
        self.embedder = embedder
        self.schema = schema
        self.table = table
        self.collection = collection

    def add_content(
        self,
        name: str,
        text_content: str,
        reader: TextReader,
        skip_if_exists: bool = True
    ) -> None:
        """
        Add content to knowledge base (Agno API).

        This method:
        1. Generates embedding for text_content
        2. Inserts to Qdrant (vector)
        3. Inserts to Doltgres (metadata + qdrant_point_id)
        4. Creates Dolt commit
        """
        # Generate embedding
        embedding = self.embedder.get_embedding(text_content)

        # Parse JSON payload
        payload = json.loads(text_content)

        # Prepare data for Doltgres
        data = {
            "name": name,
            "content": text_content,
            "question": payload.get("question", ""),
            "query": payload.get("query", ""),
            "summary": payload.get("summary", ""),
            "notes": payload.get("notes", ""),
            "created_at": datetime.utcnow().isoformat()
        }

        # Check if exists (if skip_if_exists=True)
        if skip_if_exists:
            if self._exists(name):
                logger.info(f"Skipping: {name} already exists")
                return

        # Insert to Doltgres + Qdrant
        result = self.client.insert_with_embedding(
            schema=self.schema,
            table=self.table,
            collection=self.collection,
            data=data,
            embedding=embedding,
            commit_message=f"Saved query: {name}"
        )

        logger.info(f"✅ Saved to hybrid DB: {name} (Doltgres ID={result['db_id']}, Qdrant ID={result['qdrant_point_id']})")

    def search(
        self,
        query: str,
        limit: int = 5,
        score_threshold: float = 0.7
    ) -> List[Dict[str, Any]]:
        """
        Search knowledge base by semantic similarity (Agno API).

        This method:
        1. Generates embedding for query
        2. Searches Qdrant for similar vectors
        3. Retrieves matching rows from Doltgres
        4. Returns results in Agno format
        """
        # Generate query embedding
        query_embedding = self.embedder.get_embedding(query)

        # Search Qdrant
        results = self.client.search_similar(
            collection=self.collection,
            query_vector=query_embedding,
            limit=limit,
            score_threshold=score_threshold
        )

        # Retrieve full rows from Doltgres
        enriched_results = []
        for result in results:
            point_id = result["qdrant_point_id"]

            # Query Doltgres for row with this qdrant_point_id
            row = self._get_row_by_point_id(point_id)

            if row:
                enriched_results.append({
                    "name": row["name"],
                    "content": row["content"],
                    "score": result["score"],
                    "metadata": {
                        "question": row["question"],
                        "query": row["query"],
                        "summary": row["summary"],
                        "notes": row["notes"]
                    }
                })

        return enriched_results

    def _exists(self, name: str) -> bool:
        """Check if entry with this name already exists."""
        # Query Doltgres
        # Implementation uses HybridDBClient's cursor
        pass

    def _get_row_by_point_id(self, point_id: str) -> Optional[Dict]:
        """Retrieve row from Doltgres by qdrant_point_id."""
        # Query Doltgres
        # Implementation uses HybridDBClient's cursor
        pass

    def get_commit_history(self, limit: int = 10):
        """Get version control history for knowledge base."""
        return self.client.get_commit_history(limit)
```

**Testing:**
- Unit tests for add_content, search, _exists
- Mock embedder for testing
- Verify Doltgres + Qdrant integration

**Success Criteria:**
- ✅ Can add content via `add_content()`
- ✅ Content appears in both Doltgres and Qdrant
- ✅ Can search via `search()` and get results
- ✅ Dolt commits created automatically

---

### Phase 2: Integrate with SQL Agent (Day 3)

**Goal:** Replace PgVector with HybridKnowledge in SQL Agent

**File to Modify:** `agents/sql/sql_agent.py`

**Change 1: Import HybridKnowledge** (Line ~10)
```python
# OLD:
from agno.knowledge.vector_db import PgVector

# NEW:
from core.hybrid_knowledge import HybridKnowledge
```

**Change 2: Replace Knowledge Initialization** (Lines 25-41)
```python
# OLD:
sql_agent_knowledge = Knowledge(
    name="SQL Agent Knowledge",
    vector_db=PgVector(
        db_url=get_db_url(),
        table_name="sql_agent_knowledge",
        search_type=SearchType.hybrid,
        embedder=OpenAIEmbedder(...)
    ),
)

# NEW:
import os

sql_agent_knowledge = HybridKnowledge(
    schema="ai",
    table="sql_agent_knowledge",
    collection="sql_agent_vectors",
    doltgres_url=get_db_url(),  # Returns Doltgres URL from env
    qdrant_url=os.getenv("QDRANT_URL", "http://13.53.217.206:6333"),
    qdrant_api_key=os.getenv("QDRANT_API_KEY"),
    embedder=OpenAIEmbedder(
        id="openai/text-embedding-3-small",
        base_url="https://openrouter.ai/api/v1",
        api_key=os.getenv("OPENROUTER_API_KEY")
    ),
    auto_commit=True  # Enable version control
)
```

**Change 3: No Changes to save_validated_query** (Lines 56-97)
```python
# This function stays the same!
# It calls sql_agent_knowledge.add_content(), which now routes to HybridKnowledge
def save_validated_query(...):
    sql_agent_knowledge.add_content(
        name=name,
        text_content=json.dumps(payload),
        reader=TextReader(),
        skip_if_exists=True,
    )
```

**Change 4: Update Environment Variables**

Add to `.env` or Docker environment:
```bash
# Qdrant Configuration
QDRANT_URL=http://13.53.217.206:6333
QDRANT_API_KEY=mYKJRv/rn9eTyOTC2GzbFjdixFJ6Je7+3Fe1WExjkCk=

# Doltgres Configuration (already exists)
DB_HOST=13.53.217.206
DB_PORT=5433
DB_DATABASE=ai
DB_USER=postgres
DB_PASS=password
```

**Testing:**
- Test SQL Agent with new knowledge base
- Execute query → validate → save
- Verify data in both Doltgres and Qdrant
- Check Dolt commit created

**Success Criteria:**
- ✅ SQL Agent starts without errors
- ✅ Can search knowledge base before generating query
- ✅ Can save validated query after execution
- ✅ Data appears in Doltgres (metadata) and Qdrant (vectors)
- ✅ Dolt commits track knowledge base changes

---

### Phase 3: Migrate Existing Knowledge Base (Day 4)

**Goal:** Move existing queries from PostgreSQL to Doltgres + Qdrant

**File to Create:** `scripts/migrate_knowledge_to_hybrid.py` (~200 lines)

**Algorithm:**
```
1. Connect to OLD PostgreSQL database
2. Connect to NEW HybridDBClient
3. Query all rows from old sql_agent_knowledge table:
   SELECT id, name, content, embedding::text FROM ai.sql_agent_knowledge;
4. For each row:
   a. Parse embedding from text format to list[float]
   b. Parse content JSON
   c. Insert to HybridDBClient:
      - Vector → Qdrant
      - Metadata → Doltgres
5. Create Dolt commit: "Migrated {count} queries from PostgreSQL"
6. Verify migration:
   - Count rows in Doltgres
   - Count vectors in Qdrant
   - Test search query
```

**Implementation:**
```python
import psycopg2
import json
from core.hybrid_db_client import HybridDBClient

def migrate_knowledge():
    # Connect to old PostgreSQL
    old_conn = psycopg2.connect(
        host="13.53.217.206",
        port=5432,  # OLD PostgreSQL port
        database="ai",
        user="ai",
        password="ai"
    )

    # Connect to Hybrid DB
    hybrid_client = HybridDBClient(
        doltgres_url="postgresql://postgres:password@13.53.217.206:5433/ai",
        qdrant_url="http://13.53.217.206:6333",
        qdrant_api_key="...",
        auto_commit=False  # Manual commit at end
    )

    # Fetch all rows from old DB
    cursor = old_conn.cursor()
    cursor.execute("SELECT id, name, content, embedding::text FROM ai.sql_agent_knowledge")
    rows = cursor.fetchall()

    migrated_count = 0

    for row in rows:
        old_id, name, content, embedding_text = row

        # Parse embedding from pgvector text format: '[0.1, 0.2, ...]'
        embedding = json.loads(embedding_text)

        # Parse content JSON
        payload = json.loads(content)

        # Prepare data
        data = {
            "name": name,
            "content": content,
            "question": payload.get("question", ""),
            "query": payload.get("query", ""),
            "summary": payload.get("summary", ""),
            "notes": payload.get("notes", "")
        }

        # Insert to Hybrid DB
        try:
            result = hybrid_client.insert_with_embedding(
                schema="ai",
                table="sql_agent_knowledge",
                collection="sql_agent_vectors",
                data=data,
                embedding=embedding,
                commit_message=None  # Will commit all at once
            )

            migrated_count += 1
            print(f"✅ Migrated: {name} (Qdrant ID: {result['qdrant_point_id']})")

        except Exception as e:
            print(f"❌ Failed to migrate {name}: {e}")

    # Create single Dolt commit for entire migration
    hybrid_client.create_dolt_commit(f"Migrated {migrated_count} queries from PostgreSQL")

    print(f"\n✅ Migration complete: {migrated_count} queries migrated")

    # Verify
    print("\n🔍 Verification:")
    commits = hybrid_client.get_commit_history(limit=1)
    print(f"Latest Dolt commit: {commits[0]['message']}")

    hybrid_client.close()
    old_conn.close()

if __name__ == "__main__":
    migrate_knowledge()
```

**Testing:**
- Run migration script
- Verify counts match (old DB → new DB)
- Test search query
- Check Dolt log

**Success Criteria:**
- ✅ All queries migrated from PostgreSQL
- ✅ Vector counts match in Qdrant
- ✅ Row counts match in Doltgres
- ✅ Search returns expected results
- ✅ Dolt commit shows migration

---

### Phase 4: End-to-End Testing (Day 5)

**Goal:** Verify complete system works with both internal and external data

**Test Case 1: Internal Data (Doltgres) + Auto-Save**
```
User: "Show me all agno sessions from the last week"

Expected Flow:
1. SQL Agent searches HybridKnowledge for similar queries
2. Finds no matches (or finds related queries)
3. Generates SQL: SELECT * FROM agno_sessions WHERE created_at > NOW() - INTERVAL '7 days'
4. VirtualSQLTools routes to Doltgres (real table)
5. Executes query, returns results
6. User validates: "Yes, save this query"
7. save_validated_query() calls HybridKnowledge.add_content()
8. Saves to Doltgres + Qdrant
9. Creates Dolt commit

Verify:
- ✅ Results returned from Doltgres
- ✅ Query saved to ai.sql_agent_knowledge table
- ✅ Vector saved to sql_agent_vectors collection in Qdrant
- ✅ Dolt commit created with message "Saved query: Fetch recent agno sessions"
```

**Test Case 2: External Data (MCP) + Auto-Save**
```
User: "Get my unread emails from Bob"

Expected Flow:
1. SQL Agent searches HybridKnowledge
2. Generates SQL: SELECT * FROM gmail_emails WHERE sender='bob' AND is_unread=true
3. VirtualSQLTools routes to MCP (virtual table)
4. Translates to MCP params: {from: 'bob', q: 'is:unread'}
5. Calls ComposeIO Gateway → Gmail API
6. Returns results
7. User validates: "Yes, save this query"
8. Saves to Doltgres + Qdrant
9. Creates Dolt commit

Verify:
- ✅ Results returned from Gmail API
- ✅ Query saved to hybrid DB
- ✅ Dolt commit created
```

**Test Case 3: Knowledge Base Search**
```
User: "Show me emails from Bob again"

Expected Flow:
1. SQL Agent searches HybridKnowledge
2. HybridKnowledge.search() generates embedding for "emails from Bob"
3. Searches Qdrant, finds previous query (Test Case 2)
4. Retrieves metadata from Doltgres
5. SQL Agent reuses learned query pattern
6. Executes via MCP

Verify:
- ✅ Knowledge base search finds previous query
- ✅ Agent reuses pattern instead of regenerating
- ✅ Faster execution (leverages learning)
```

**Test Case 4: Version Control History**
```
Query Dolt log to see knowledge base evolution:

SELECT * FROM dolt_log LIMIT 10;

Expected:
- Commit: "Migrated 50 queries from PostgreSQL"
- Commit: "Saved query: Fetch recent agno sessions"
- Commit: "Saved query: Get unread emails from Bob"

Verify:
- ✅ All knowledge base changes tracked
- ✅ Can view history of learning
- ✅ Can revert if needed (dolt_checkout)
```

**Performance Testing:**
- Measure auto-save latency (target: <2 seconds)
- Measure search latency (target: <500ms)
- Verify Dolt commit overhead (<100ms)

**Success Criteria:**
- ✅ Can query internal data (Doltgres) and save to hybrid DB
- ✅ Can query external data (MCP) and save to hybrid DB
- ✅ Knowledge base search returns relevant results
- ✅ Version control tracks all changes
- ✅ No regressions in existing functionality

---

## Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────┐
│                         SQL AGENT                                 │
│                                                                   │
│  ┌──────────────────┐         ┌─────────────────────────────┐   │
│  │ HybridKnowledge  │         │   VirtualSQLTools           │   │
│  │                  │         │                             │   │
│  │ - add_content()  │         │  Query Router:              │   │
│  │ - search()       │         │  • Virtual tables → MCP     │   │
│  │                  │         │  • Real tables → Doltgres   │   │
│  └────────┬─────────┘         └────────┬────────────────────┘   │
│           │                            │                         │
└───────────┼────────────────────────────┼─────────────────────────┘
            │                            │
            ▼                            ▼
   ┌────────────────────┐       ┌───────────────────┐
   │ HybridDBClient     │       │   Doltgres        │
   │                    │       │   (Internal Data) │
   │ - insert_with_     │◄──────┤                   │
   │   embedding()      │       │ Tables:           │
   │ - search_similar() │       │ • agno_sessions   │
   │ - create_dolt_     │       │ • agno_traces     │
   │   commit()         │       │ • sql_agent_      │
   └─────┬──────┬───────┘       │   knowledge       │
         │      │               └───────────────────┘
         │      │
         │      └──────────────┐
         │                     │
         ▼                     ▼
   ┌─────────────┐      ┌──────────────────┐
   │   Qdrant    │      │  Dolt Version    │
   │   (Vectors) │      │  Control         │
   │             │      │                  │
   │ Collections:│      │ • dolt_log       │
   │ • sql_agent_│      │ • dolt_commits   │
   │   vectors   │      │ • dolt_branches  │
   └─────────────┘      └──────────────────┘

   ┌─────────────────────────────────┐
   │  ComposeIO Gateway (MCP)        │
   │  (External Data)                │
   │                                 │
   │  Virtual Tables:                │
   │  • gmail_emails                 │
   │  • slack_messages               │
   └─────────────────────────────────┘
```

---

## Files to Create/Modify

### Files to Create

1. **`core/hybrid_knowledge.py`** (~300 lines)
   - HybridKnowledge class (Agno VectorDB interface)
   - Methods: add_content(), search(), _exists(), _get_row_by_point_id()
   - Unit tests

2. **`scripts/migrate_knowledge_to_hybrid.py`** (~200 lines)
   - Migration script from PostgreSQL to Doltgres + Qdrant
   - Verification functions

3. **`tests/test_hybrid_knowledge.py`** (~250 lines)
   - Unit tests for HybridKnowledge
   - Integration tests with HybridDBClient
   - Mock embedder for testing

### Files to Modify

1. **`agents/sql/sql_agent.py`** (~10 lines changed)
   - Line ~10: Import HybridKnowledge instead of PgVector
   - Lines 25-41: Replace Knowledge initialization
   - Add environment variable for Qdrant

2. **`.env`** or Docker environment (~4 lines added)
   - QDRANT_URL
   - QDRANT_API_KEY

3. **`docker-compose.yml`** (if using Docker) (~4 lines added)
   - Add QDRANT_URL and QDRANT_API_KEY to sql-agent service

---

## Risk Assessment

### High Risks

**1. Agno Knowledge API Compatibility**
- **Risk:** HybridKnowledge doesn't implement all methods expected by Agno
- **Mitigation:** Start with minimal interface (add_content, search), expand as needed
- **Fallback:** Keep PgVector as fallback option

**2. Embedding Generation Failures**
- **Risk:** OpenRouter API fails during auto-save
- **Mitigation:** Add retry logic with exponential backoff
- **Fallback:** Queue failed saves for retry

### Medium Risks

**3. Migration Data Loss**
- **Risk:** Migration script fails, data lost
- **Mitigation:** Run migration in transaction, test on copy first
- **Fallback:** Keep old PostgreSQL database until verified

**4. Performance Degradation**
- **Risk:** Dolt commits slow down auto-save
- **Mitigation:** Measure performance, make auto_commit optional
- **Fallback:** Disable auto-commit if too slow

### Low Risks

**5. Qdrant Connection Issues**
- **Risk:** Qdrant service down during save
- **Mitigation:** Add connection retry logic
- **Fallback:** Log error, continue with Doltgres only

**6. Version Control Overhead**
- **Risk:** Too many commits clutter history
- **Mitigation:** Batch commits (e.g., daily), or squash commits
- **Fallback:** Disable auto-commit

---

## Success Metrics

### Technical Metrics

- ✅ **Knowledge Base Coverage:** >90% of saved queries in hybrid DB
- ✅ **Search Accuracy:** >80% relevant results in top 5
- ✅ **Auto-Save Success Rate:** >99% saves complete successfully
- ✅ **Search Latency:** <500ms average
- ✅ **Save Latency:** <2 seconds average
- ✅ **Version Control:** 100% of saves tracked in Dolt log

### Functional Metrics

- ✅ **Internal Data Queries:** SQL Agent can query meta_ads, agno_sessions, etc.
- ✅ **External Data Queries:** SQL Agent can query Gmail, Slack via MCP
- ✅ **Learning Loop:** Validated queries saved to hybrid DB
- ✅ **Knowledge Reuse:** Agent finds and reuses previous queries
- ✅ **Version History:** Can view evolution of knowledge base

### User Experience Metrics

- ✅ **No Regressions:** All existing functionality still works
- ✅ **Transparent Migration:** Users don't notice backend change
- ✅ **Improved Insights:** Can analyze knowledge base evolution with Dolt
- ✅ **Faster Responses:** Knowledge base search speeds up repeat queries

---

## Timeline Estimate

**Phase 1:** Create HybridKnowledge Wrapper
- Days 1-2: Implementation + unit tests
- Estimated: 12-16 hours

**Phase 2:** Integrate with SQL Agent
- Day 3: Code changes + testing
- Estimated: 6-8 hours

**Phase 3:** Migrate Existing Knowledge
- Day 4: Migration script + verification
- Estimated: 6-8 hours

**Phase 4:** End-to-End Testing
- Day 5: Testing all scenarios + bug fixes
- Estimated: 6-8 hours

**Total: 5 days (30-40 hours)**

---

## Next Steps After Plan Approval

1. **Create HybridKnowledge class** (Phase 1)
   - Implement add_content() method
   - Implement search() method
   - Write unit tests

2. **Update SQL Agent** (Phase 2)
   - Replace PgVector with HybridKnowledge
   - Update environment variables
   - Test with sample queries

3. **Run Migration** (Phase 3)
   - Create migration script
   - Test on copy of data first
   - Run production migration
   - Verify data integrity

4. **End-to-End Testing** (Phase 4)
   - Test internal data queries + auto-save
   - Test external data queries + auto-save
   - Test knowledge base search
   - Verify version control history

5. **Production Deployment**
   - Update Docker containers with new environment variables
   - Monitor for errors
   - Verify learning loop working

---

## Summary

This plan completes the Doltgres + Qdrant hybrid database integration by fixing the critical gap: the SQL Agent's knowledge base and auto-save pipeline.

**Key Benefits:**
- ✅ **Unified System:** Both internal (Doltgres) and external (MCP) data work with same learning loop
- ✅ **Version Control:** Track how knowledge base evolves over time
- ✅ **Better Performance:** Qdrant optimized for vector search
- ✅ **Analytics-Ready:** Can analyze query patterns with Dolt time-travel queries
- ✅ **Low Risk:** Minimal code changes, gradual migration, fallback options

**Estimated Timeline:** 5 days to full implementation

**Files to Create:** 3 files (~750 lines total)
**Files to Modify:** 2 files (~14 lines changed)

The implementation maintains backward compatibility with Agno's Knowledge API while enabling powerful new capabilities through Doltgres version control and Qdrant vector search.
