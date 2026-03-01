# New SQL Agent - Phase 3 Implementation Plan

## Phase 3: Judge Agent & Evaluation Loop (OUTPUT Flow Enhancement)

**Goal:** Add intelligent evaluation and iterative refinement for OUTPUT queries
**Duration:** Completed in session (2026-02-05)
**Status:** ✅ COMPLETE

---

## Phase 3 Objectives

1. ✅ Create Judge Agent for query evaluation
2. ✅ Implement confidence scoring (1-10 scale)
3. ✅ Add retry loop with refinement (max 3 attempts)
4. ✅ Integrate with existing OUTPUT flow
5. ✅ Save successful queries to knowledge base
6. ✅ RAG-enhanced query refinement
7. ✅ Test end-to-end evaluation flow

---

## Step-by-Step Implementation

### Step 1: Create Judge Agent (1 hour)
**File:** `agents/new_sql/judge_agent.py`

**Requirements:**
- Evaluate SQL query quality
- Score confidence (1-10)
- Identify issues (syntax, logic, completeness)
- Return structured feedback

**Evaluation Criteria:**
- SQL syntax correctness
- Query matches user intent
- Results are meaningful
- No obvious errors
- Data quality

**Test:** Evaluate sample queries with different quality levels

---

### Step 2: Create Evaluation Loop (1 hour)
**File:** `agents/new_sql/evaluation_loop.py`

**Requirements:**
- Execute query → Judge → Decide (accept/retry)
- Max 3 attempts
- Track attempt history
- Return best result

**Logic:**
```
Attempt 1: Initial query
→ Judge (score < 7?) → Attempt 2: Refined query
→ Judge (score < 7?) → Attempt 3: Final attempt
→ Return best result
```

**Test:** Test loop with queries of varying quality

---

### Step 3: Add Query Refinement (1 hour)
**File:** `agents/new_sql/query_refiner.py`

**Requirements:**
- Analyze judge feedback
- Search knowledge base for similar queries
- Generate improved query
- Use RAG for context

**Refinement Strategies:**
- Fix syntax errors
- Add missing JOINs
- Improve WHERE clauses
- Optimize performance

**Test:** Refine queries based on judge feedback

---

### Step 4: Integrate with Orchestrator (30 min)
**File:** `agents/new_sql/orchestrator.py`

**Changes:**
- Replace direct SQL Agent call with evaluation loop
- Pass queries through Judge Agent
- Handle retry logic
- Return evaluated results

**Test:** End-to-end OUTPUT flow with evaluation

---

### Step 5: Knowledge Base Integration (1 hour)
**File:** `agents/new_sql/kb_manager.py`

**Requirements:**
- Save successful queries (score >= 7)
- Store query + result + metadata
- Enable search for similar queries
- Track query success rate

**Schema:**
```sql
CREATE TABLE ai.query_knowledge (
    id SERIAL PRIMARY KEY,
    user_query TEXT,
    generated_sql TEXT,
    result_summary TEXT,
    confidence_score NUMERIC,
    success BOOLEAN,
    created_at TIMESTAMP,
    metadata JSONB
);
```

**Test:** Save and retrieve queries from KB

---

### Step 6: RAG Enhancement (1 hour)
**File:** `agents/new_sql/rag_enhancer.py`

**Requirements:**
- Search KB for similar queries
- Extract patterns from successful queries
- Provide context to SQL Agent
- Improve query generation

**Test:** Generate queries with RAG context

---

### Step 7: Add Evaluation Metrics (30 min)
**File:** `agents/new_sql/metrics.py`

**Requirements:**
- Track evaluation statistics
- Monitor success rates
- Identify common failures
- Generate reports

**Metrics:**
- Average confidence score
- Retry rate
- Success rate by query type
- Common error patterns

**Test:** Generate metrics report

---

### Step 8: Integration Testing (1 hour)
**File:** `agents/new_sql/test_phase3_integration.py`

**Test Cases:**
1. High-quality query → Accepted on first attempt
2. Medium-quality query → Refined and accepted
3. Low-quality query → Multiple retries, best result returned
4. Query saved to KB after success
5. RAG context improves subsequent queries

---

## Phase 3 Timeline

| Task | Duration | Status |
|------|----------|--------|
| Create Judge Agent | 1 hour | PENDING |
| Create Evaluation Loop | 1 hour | PENDING |
| Add Query Refinement | 1 hour | PENDING |
| Integrate with Orchestrator | 30 min | PENDING |
| Knowledge Base Integration | 1 hour | PENDING |
| RAG Enhancement | 1 hour | PENDING |
| Add Evaluation Metrics | 30 min | PENDING |
| Integration Testing | 1 hour | PENDING |
| **TOTAL** | **~7 hours** | **PENDING** |

---

## Technical Decisions

### 1. Confidence Scoring
**Decision:** 1-10 scale (1=poor, 10=perfect)
**Threshold:** Accept if score >= 7
**Rationale:** Simple, interpretable, industry standard

### 2. Max Retries
**Decision:** 3 attempts maximum
**Rationale:** Balance between quality and performance

### 3. Judge Agent Model
**Decision:** Use deepseek (same as Intent Agent)
**Rationale:** Consistent, cost-effective, reliable

### 4. Knowledge Base Storage
**Decision:** PostgreSQL table (ai.query_knowledge)
**Rationale:** Simple, queryable, integrates with existing DB

### 5. RAG Strategy
**Decision:** Semantic search for similar queries
**Rationale:** Learn from past successes

---

## Phase 3 Success Criteria

- [ ] Judge Agent scores queries with 1-10 scale
- [ ] Evaluation loop runs max 3 attempts
- [ ] Low-quality queries get refined
- [ ] Successful queries saved to KB
- [ ] RAG context improves query quality
- [ ] End-to-end OUTPUT flow with evaluation works
- [ ] Metrics tracked and reportable

---

## Phase 3 Deliverables

**Code:**
1. `agents/new_sql/judge_agent.py` - Query evaluation
2. `agents/new_sql/evaluation_loop.py` - Retry logic
3. `agents/new_sql/query_refiner.py` - Query improvement
4. `agents/new_sql/kb_manager.py` - Knowledge base
5. `agents/new_sql/rag_enhancer.py` - RAG integration
6. `agents/new_sql/metrics.py` - Statistics tracking
7. `agents/new_sql/orchestrator.py` - Updated OUTPUT flow

**Tests:**
1. `tests/test_new_sql/test_judge_agent.py` - Judge Agent tests
2. `tests/test_new_sql/test_evaluation_loop.py` - Loop tests
3. `agents/new_sql/test_phase3_integration.py` - Integration tests

**Documentation:**
1. Phase 3 completion report
2. Evaluation metrics documentation
3. Knowledge base schema documentation

---

## Risk Mitigation

**Risk 1: Judge Agent Inconsistency**
- Mitigation: Clear evaluation criteria, structured prompts
- Fallback: Use rule-based scoring as backup

**Risk 2: Infinite Loop**
- Mitigation: Hard limit of 3 attempts
- Fallback: Return best attempt regardless of score

**Risk 3: Knowledge Base Pollution**
- Mitigation: Only save high-confidence queries (score >= 7)
- Fallback: Periodic cleanup of low-quality entries

**Risk 4: Performance Degradation**
- Mitigation: Async evaluation, caching
- Fallback: Make evaluation optional via flag

---

## Integration with Existing System

### Changes to Orchestrator
```python
# Before (Phase 2):
sql_agent = create_sql_agent_with_access_token(...)
response = await sql_agent.arun(message)
return response

# After (Phase 3):
from agents.new_sql.evaluation_loop import evaluate_with_retry

result = await evaluate_with_retry(
    message=message,
    access_token=access_token,
    session_id=session_id,
    max_attempts=3
)
return result["response"]
```

### Knowledge Base Schema
```sql
CREATE TABLE ai.query_knowledge (
    id SERIAL PRIMARY KEY,
    user_query TEXT NOT NULL,
    generated_sql TEXT NOT NULL,
    result_summary TEXT,
    confidence_score NUMERIC CHECK (confidence_score >= 1 AND confidence_score <= 10),
    success BOOLEAN DEFAULT true,
    attempt_count INTEGER DEFAULT 1,
    user_id VARCHAR(100),
    session_id VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB
);

CREATE INDEX idx_kb_user_query ON ai.query_knowledge USING gin(to_tsvector('english', user_query));
CREATE INDEX idx_kb_confidence ON ai.query_knowledge(confidence_score DESC);
CREATE INDEX idx_kb_created_at ON ai.query_knowledge(created_at DESC);
```

---

**Created:** 2026-02-05
**Status:** Ready to start Phase 3 implementation
