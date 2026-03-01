# 🔄 Hybrid Migration Plan: PostgreSQL → Doltgres + Qdrant

**Date:** February 4, 2026
**Goal:** Migrate from PostgreSQL+pgvector to Doltgres (relational) + Qdrant (vectors)

---

## 📋 Architecture Overview

### Before (Current)
```
PostgreSQL with pgvector
├─ Relational data (tables, rows)
└─ Vector embeddings (pgvector columns)
```

### After (Target)
```
Doltgres (Relational DB)          Qdrant (Vector DB)
├─ Tables (no vectors)            ├─ Collections
├─ Metadata                       ├─ Vector embeddings
├─ Foreign keys                   └─ Point IDs → Link to Doltgres
└─ Version control
```

---

## 🎯 Migration Phases

### Phase 1: Analyze Current Data Structure ✅ NEXT
**Goal:** Identify all tables with vectors and plan the split

**Script:** `scripts/migration/analyze_current_db.py`

**What it does:**
1. Scan PostgreSQL for all tables with `vector` columns
2. Generate inventory of:
   - Tables with vectors → Need to split
   - Tables without vectors → Direct migrate to Doltgres
   - Vector dimensions (1536 for OpenAI embeddings)
3. Create migration checklist

**Output:** `migration_inventory.json`

---

### Phase 2: Export Vectors to Qdrant
**Goal:** Move all vector embeddings from pgvector to Qdrant

**Script:** `scripts/migration/export_vectors_to_qdrant.py`

**Process:**
1. For each table with vectors:
   - Read all rows with embeddings
   - Extract: `id`, `embedding`, metadata
   - Upload to Qdrant collection
   - Store Qdrant point ID → Save back to temp mapping table

**Example:**
```sql
-- PostgreSQL: sql_agent_knowledge table
id | use_case | params | embedding (vector 1536)
1  | "fetch"  | {...}  | [0.1, 0.2, ..., 0.9]

-- Qdrant: sql_agent_vectors collection
point_id: "uuid-1"
vector: [0.1, 0.2, ..., 0.9]
payload: {db_id: 1, use_case: "fetch", params: {...}}

-- Doltgres: sql_agent_knowledge table (no vector column)
id | use_case | params | qdrant_point_id
1  | "fetch"  | {...}  | "uuid-1"
```

**Collections to populate:**
- `sql_agent_vectors`
- `gmail_vectors`
- `slack_vectors`
- `googledocs_vectors`
- `google_analytics_4_vectors`

---

### Phase 3: Export Relational Data to Doltgres
**Goal:** Move all tables (without vector columns) to Doltgres

**Script:** `scripts/migration/export_to_doltgres.py`

**Process:**
1. For each table:
   - If has vectors: DROP vector column, ADD qdrant_point_id column
   - Export to SQL dump (no vectors)
   - Import to Doltgres
   - Create initial commit

**Tables to migrate:**
- `olist_ecommerce.*` (all e-commerce data)
- `sql_agent_knowledge` (without embeddings)
- `gmail_integration_knowledge` (without embeddings)
- `slack_integration_knowledge` (without embeddings)
- `googledocs_integration_knowledge` (without embeddings)
- `google_analytics_4_integration_knowledge` (without embeddings)
- All other tables

---

### Phase 4: Create Unified Data Upload Scripts
**Goal:** New data uploads work with both Doltgres and Qdrant

**Script:** `core/hybrid_db_client.py`

**Usage:**
```python
from core.hybrid_db_client import HybridDBClient

# Initialize
db = HybridDBClient(
    doltgres_url="postgresql://...",
    qdrant_url="http://13.53.217.206:6333",
    qdrant_api_key="..."
)

# Upload new dataset with embeddings
db.insert_with_embedding(
    table="sql_agent_knowledge",
    collection="sql_agent_vectors",
    data={
        "use_case": "fetch emails",
        "params": {...},
    },
    embedding=[0.1, 0.2, ..., 0.9]
)

# Result:
# 1. Insert row to Doltgres (without embedding)
# 2. Insert vector to Qdrant
# 3. Link them via qdrant_point_id
# 4. Auto-commit to Doltgres (version control)
```

---

### Phase 5: Testing & Validation
**Goal:** Ensure data integrity and functionality

**Test Scripts:**
1. `tests/test_migration_integrity.py` - Verify all data migrated
2. `tests/test_vector_search.py` - Test Qdrant similarity search
3. `tests/test_hybrid_queries.py` - Test queries across both DBs
4. `tests/test_new_uploads.py` - Test new data uploads

---

## 📝 Migration Checklist

### Pre-Migration
- [ ] Backup PostgreSQL database
- [ ] Doltgres running and accessible
- [ ] Qdrant running on AWS EC2 (13.53.217.206:6333)
- [ ] Qdrant collections created (5 collections)
- [ ] Install Python dependencies: `pip install qdrant-client psycopg2 sqlalchemy`

### Phase 1: Analysis
- [ ] Run analysis script
- [ ] Review migration inventory
- [ ] Confirm tables to migrate

### Phase 2: Vector Migration
- [ ] Export vectors from PostgreSQL
- [ ] Upload vectors to Qdrant
- [ ] Verify vector counts match
- [ ] Test vector search works

### Phase 3: Relational Migration
- [ ] Drop vector columns from PostgreSQL dumps
- [ ] Add qdrant_point_id columns
- [ ] Import to Doltgres
- [ ] Create initial Doltgres commit
- [ ] Verify row counts match

### Phase 4: Code Updates
- [ ] Create HybridDBClient class
- [ ] Update application code to use hybrid client
- [ ] Test new data uploads
- [ ] Test semantic search
- [ ] Test regular SQL queries

### Phase 5: Validation
- [ ] Run all test scripts
- [ ] Verify data integrity
- [ ] Performance testing
- [ ] Backup new databases

### Post-Migration
- [ ] Decommission old PostgreSQL (after 30 days)
- [ ] Update documentation
- [ ] Train team on new architecture

---

## 🛠️ Scripts to Create

### 1. Analysis Script
**File:** `scripts/migration/analyze_current_db.py`
- Scans PostgreSQL for vector columns
- Generates migration inventory
- Estimates migration time

### 2. Vector Export Script
**File:** `scripts/migration/export_vectors_to_qdrant.py`
- Exports all vectors from pgvector
- Uploads to Qdrant collections
- Creates mapping table

### 3. Relational Export Script
**File:** `scripts/migration/export_to_doltgres.py`
- Exports tables without vectors
- Imports to Doltgres
- Creates version control commits

### 4. Hybrid DB Client
**File:** `core/hybrid_db_client.py`
- Unified interface for both databases
- Handles new data uploads
- Manages links between Doltgres and Qdrant

### 5. Test Scripts
**Files:** `tests/test_*.py`
- Data integrity tests
- Functionality tests
- Performance tests

---

## 🚨 Rollback Plan

If migration fails:

1. **Keep PostgreSQL running** (don't delete until 30 days after migration)
2. **Snapshot Qdrant data** before migration
3. **Doltgres commits allow rollback** to any point in time

**Rollback command:**
```sql
-- In Doltgres
CALL DOLT_RESET('--hard', 'commit_hash_before_migration');
```

---

## 📊 Expected Timeline

| Phase | Duration | Risk |
|-------|----------|------|
| Phase 1: Analysis | 1 hour | Low |
| Phase 2: Vector Export | 2-4 hours | Medium |
| Phase 3: Relational Export | 2-4 hours | Medium |
| Phase 4: Code Updates | 1 day | High |
| Phase 5: Testing | 1 day | Medium |
| **Total** | **2-3 days** | **Medium** |

---

## 🔗 Connection Details

### Doltgres (Local Test)
- **Host:** localhost
- **Port:** 5433
- **User:** postgres
- **Password:** password
- **Database:** postgres

### Qdrant (AWS EC2 Production)
- **URL:** http://13.53.217.206:6333
- **API Key:** mYKJRv/rn9eTyOTC2GzbFjdixFJ6Je7+3Fe1WExjkCk=
- **Collections:** 5 (sql_agent_vectors, gmail_vectors, slack_vectors, googledocs_vectors, google_analytics_4_vectors)

### PostgreSQL (Current Production)
- **Host:** localhost
- **Port:** 5432
- **User:** ai
- **Password:** ai
- **Database:** ai

---

## 📈 Success Metrics

✅ **Data Integrity:**
- All rows migrated (row count matches)
- All vectors migrated (point count matches)
- All foreign keys preserved

✅ **Functionality:**
- Semantic search works (Qdrant)
- SQL queries work (Doltgres)
- New data uploads work (both)

✅ **Performance:**
- Vector search: <100ms
- SQL queries: <50ms
- Version control: Works

---

## 🎯 Next Steps

1. **Review this plan** - Make sure it covers everything
2. **Create Phase 1 script** - Analyze current database
3. **Run analysis** - Get migration inventory
4. **Proceed with migration** - Phase by phase with testing

Ready to start Phase 1?
