# New SQL Agent - Phase 2 Implementation Plan

## Phase 2: Schema Agent (INJECTION Flow)

**Goal:** Implement automatic schema inference and data loading from CSV uploads
**Duration:** 1 week
**Status:** STARTING

---

## Phase 2 Objectives

1. ✅ Handle CSV file uploads in API
2. ✅ Create Schema Agent for schema inference
3. ✅ Implement data type detection from CSV
4. ✅ Generate DDL (CREATE TABLE) statements
5. ✅ Load data into Doltgres (using raw SQL pattern)
6. ✅ Create Dolt commits for version control
7. ✅ Register schema in RAG system (Step 3C)
8. ✅ Test end-to-end INJECTION flow

---

## Step-by-Step Implementation

### Step 1: Modify API for File Upload (30 min)
**File:** `api/v1/chat.py`

**Changes:**
- Change endpoint to accept `multipart/form-data`
- Extract uploaded file
- Save temporarily
- Pass file path to orchestrator

**Test:** Upload CSV via API

---

### Step 2: Create Schema Agent (1 hour)
**File:** `agents/new_sql/schema_agent.py`

**Requirements:**
- Analyze CSV structure (pandas dtype detection)
- Infer SQL data types
- Generate CREATE TABLE DDL
- Return schema metadata

**Test:** Run schema inference on marketing CSV

---

### Step 3: Create Data Loader (1 hour)
**File:** `agents/new_sql/data_loader.py`

**Requirements:**
- Reuse `load_marketing_raw.py` pattern (raw SQL inserts)
- Batch insertion (100 rows per batch)
- Progress reporting
- Error handling

**Test:** Load marketing CSV into test schema

---

### Step 4: Create Schema Registry (45 min)
**File:** `agents/new_sql/schema_registry.py`

**Requirements:**
- Track available schemas
- Register new schemas after loading
- Provide schema list to SQL Agent

**Test:** Register marketing schema, verify it's available

---

### Step 5: Integrate with Orchestrator (30 min)
**File:** `agents/new_sql/orchestrator.py`

**Changes:**
- Replace INJECTION placeholder with Schema Agent call
- Pass file data to Schema Agent
- Handle Schema Agent response

**Test:** End-to-end INJECTION flow

---

### Step 6: Add Dolt Commit (30 min)
**File:** `agents/new_sql/schema_agent.py`

**Requirements:**
- Create Dolt commit after data load
- Commit message format: "Loaded {schema}.{table}: {rows} rows"
- Track commit hash

**Test:** Verify Dolt commit created

---

### Step 7: RAG Registration (Step 3C) (1 hour)
**File:** `agents/new_sql/rag_manager.py`

**Requirements:**
- Save schema metadata to RAG KB
- Link with existing HybridKnowledge
- Make schema discoverable for future queries

**Test:** Search RAG for schema, verify it's found

---

### Step 8: Integration Testing (1 hour)
**Test Cases:**
1. Upload CSV → Schema inferred → Data loaded → Success
2. Invalid CSV → Error handling
3. Duplicate schema → Handle gracefully
4. Large CSV → Progress reporting

---

## Phase 2 Timeline

| Task | Duration | Status |
|------|----------|--------|
| Modify API for file upload | 30 min | PENDING |
| Create Schema Agent | 1 hour | PENDING |
| Create Data Loader | 1 hour | PENDING |
| Create Schema Registry | 45 min | PENDING |
| Integrate with Orchestrator | 30 min | PENDING |
| Add Dolt Commit | 30 min | PENDING |
| RAG Registration | 1 hour | PENDING |
| Integration Testing | 1 hour | PENDING |
| **TOTAL** | **~6.5 hours** | **PENDING** |

---

## Technical Decisions

### 1. CSV Upload Method
**Decision:** Multipart/form-data in API
**Rationale:** Standard for file uploads, well-supported

### 2. Data Type Inference
**Decision:** Use pandas dtype + custom rules
**Rationale:**
- pandas auto-detects types
- Custom rules for edge cases (yes/no → boolean)

### 3. Data Loading Pattern
**Decision:** Raw SQL inserts (from load_marketing_raw.py)
**Rationale:** Only reliable method that works with Doltgres

### 4. Schema Naming
**Decision:** User provides schema name, or auto-generate from filename
**Format:** `uploaded_{filename}_{timestamp}`

### 5. Dolt Commits
**Decision:** One commit per upload
**Message:** `"Loaded {schema}.{table}: {rows} rows from {filename}"`

---

## Phase 2 Success Criteria

- [x] API accepts file uploads (multipart/form-data)
- [x] Schema Agent infers types correctly (>90% accuracy)
- [x] Data loads successfully into Doltgres
- [x] Dolt commit created with proper message
- [x] Schema registered in RAG system
- [x] End-to-end INJECTION flow works
- [x] Error handling for invalid CSV
- [x] Progress reporting for large files

---

## Phase 2 Deliverables

**Code:**
1. `agents/new_sql/schema_agent.py` - Schema inference agent
2. `agents/new_sql/data_loader.py` - Data loading utility
3. `agents/new_sql/schema_registry.py` - Schema tracking
4. `agents/new_sql/rag_manager.py` - RAG integration
5. `api/v1/chat.py` - File upload handling

**Tests:**
1. `tests/test_new_sql/test_schema_agent.py` - Schema inference tests
2. `tests/test_new_sql/test_data_loader.py` - Data loading tests
3. Integration test script

**Documentation:**
1. Phase 2 completion report
2. API documentation for file uploads

---

## Risk Mitigation

**Risk 1: Doltgres Data Loading Issues**
- Mitigation: Use proven raw SQL insert pattern
- Fallback: Manual troubleshooting with smaller batches

**Risk 2: Type Inference Errors**
- Mitigation: Default to VARCHAR for uncertain types
- Fallback: Allow user to specify schema manually

**Risk 3: Large File Uploads**
- Mitigation: Stream processing, progress reporting
- Fallback: Limit file size (50MB max)

**Risk 4: Dolt Commit Failures**
- Mitigation: Commit is optional, data still loads
- Fallback: Log error, continue without commit

---

**Created:** 2026-02-05
**Status:** Ready to start Phase 2 implementation
