# New SQL Agent - Phase 1 Implementation Plan

## Phase Overview

### Phase 1: Intent Detection & Basic Orchestration (This Phase)
**Goal:** Create intent classification and basic routing logic with feature flag
**Duration:** 1 week
**Status:** STARTING

### Phase 2: Schema Agent (INJECTION Flow)
**Goal:** Add CSV upload, schema inference, and data loading
**Duration:** 1 week
**Status:** PENDING

### Phase 3: Judge Agent & Evaluation Loop
**Goal:** Add response evaluation and retry mechanism
**Duration:** 1 week
**Status:** PENDING

### Phase 4: Testing & Production Deployment
**Goal:** Comprehensive testing and production rollout
**Duration:** 1 week
**Status:** PENDING

---

## Phase 1 Detailed Plan

### Objectives
1. ✅ Create Intent Agent for query classification
2. ✅ Create basic Orchestrator for routing
3. ✅ Add feature flag integration to API
4. ✅ Write unit tests
5. ✅ Test end-to-end with feature flag ON/OFF
6. ✅ Debug and fix any issues

---

## Phase 1: Step-by-Step Implementation

### Step 1: Setup Directory Structure (5 min)
```
agents/new_sql/
├── __init__.py
├── intent_agent.py       # Intent classification
├── orchestrator.py       # Main coordinator
└── README.md            # Documentation
```

**Test:** Verify directory created and importable

---

### Step 2: Create Intent Agent (30 min)

**File:** `agents/new_sql/intent_agent.py`

**Requirements:**
- Use Agno Agent framework
- Model: deepseek via OpenRouter
- Binary classification: INJECTION vs OUTPUT
- Return JSON with type and confidence

**Keywords:**
- INJECTION: upload, load, import, add, create, insert, CSV, file, data file
- OUTPUT: show, get, find, list, analyze, count, select, query, report

**Test Script:** `tests/test_new_sql/test_intent_agent.py`

---

### Step 3: Create Basic Orchestrator (45 min)

**File:** `agents/new_sql/orchestrator.py`

**Phase 1 Requirements:**
- Async function `new_sql_orchestrator()`
- Call Intent Agent
- For INJECTION: Return "INJECTION flow not implemented yet"
- For OUTPUT: Call existing SQL Agent (preserve current functionality)
- No Judge Agent yet (Phase 3)

**Test Script:** `tests/test_new_sql/test_orchestrator.py`

---

### Step 4: Add Feature Flag to API (20 min)

**File:** `api/v1/chat.py` (lines 302-315)

**Requirements:**
- Add environment variable: `ENABLE_NEW_SQL_AGENT`
- If TRUE: Call new_sql_orchestrator
- If FALSE: Call existing SQL Agent (default)
- Preserve all existing functionality

**Test:**
- Feature flag OFF → existing agent works
- Feature flag ON → new orchestrator called

---

### Step 5: Configuration (.env) (5 min)

Add to `.env`:
```bash
# New SQL Agent Configuration
ENABLE_NEW_SQL_AGENT=false
INTENT_AGENT_MODEL=deepseek/deepseek-chat
```

---

### Step 6: Unit Tests (30 min)

**Test Files:**
1. `tests/test_new_sql/test_intent_agent.py`
   - Test INJECTION classification
   - Test OUTPUT classification
   - Test edge cases

2. `tests/test_new_sql/test_orchestrator.py`
   - Test routing to correct flow
   - Test existing SQL Agent still works

---

### Step 7: Integration Testing (20 min)

**Test Cases:**
1. Feature flag OFF:
   ```bash
   curl POST /api/v1/chat -d '{"message": "Show customers"}'
   # Should use existing SQL Agent
   ```

2. Feature flag ON + OUTPUT query:
   ```bash
   ENABLE_NEW_SQL_AGENT=true
   curl POST /api/v1/chat -d '{"message": "Show customers"}'
   # Should use new orchestrator → existing SQL Agent
   ```

3. Feature flag ON + INJECTION query:
   ```bash
   ENABLE_NEW_SQL_AGENT=true
   curl POST /api/v1/chat -d '{"message": "Upload this CSV"}'
   # Should return "INJECTION flow not implemented yet"
   ```

---

### Step 8: Debug & Fix Issues (30 min)

- Fix any import errors
- Fix any async/await issues
- Fix any model initialization errors
- Verify logging works

---

## Phase 1 Success Criteria

- [x] Intent Agent classifies correctly (>90% accuracy on test cases)
- [x] Orchestrator routes to correct flow
- [x] Feature flag works (ON/OFF both functional)
- [x] No regression in existing SQL Agent functionality
- [x] All unit tests pass
- [x] Integration tests pass
- [x] No errors in logs

---

## Phase 1 Deliverables

**Code:**
1. `agents/new_sql/intent_agent.py` - Intent classification agent
2. `agents/new_sql/orchestrator.py` - Basic orchestrator
3. `api/v1/chat.py` - Modified with feature flag
4. `.env` - Configuration added

**Tests:**
1. `tests/test_new_sql/test_intent_agent.py` - Intent agent tests
2. `tests/test_new_sql/test_orchestrator.py` - Orchestrator tests

**Documentation:**
1. `agents/new_sql/README.md` - Component documentation
2. `NEW_SQL_AGENT_PHASE1_PLAN.md` - This file

---

## Phase 1 Timeline

| Task | Duration | Status |
|------|----------|--------|
| Setup directory | 5 min | PENDING |
| Create Intent Agent | 30 min | PENDING |
| Create Orchestrator | 45 min | PENDING |
| Add Feature Flag | 20 min | PENDING |
| Configuration | 5 min | PENDING |
| Unit Tests | 30 min | PENDING |
| Integration Testing | 20 min | PENDING |
| Debug & Fix | 30 min | PENDING |
| **TOTAL** | **~3 hours** | **PENDING** |

---

## Phase 1 Risk Mitigation

**Risk 1: Agno Agent Async Issues**
- Mitigation: Test async/await patterns early
- Fallback: Use sync version if needed

**Risk 2: Feature Flag Breaks Existing Flow**
- Mitigation: Test with flag OFF first
- Fallback: Keep flag OFF in production until verified

**Risk 3: Model API Issues**
- Mitigation: Test deepseek connection early
- Fallback: Use cached responses for testing

---

## After Phase 1

**Next Steps (Phase 2):**
1. Schema Agent for INJECTION flow
2. CSV upload handling in API
3. Schema inference and data loading
4. Dolt commit creation

**Next Steps (Phase 3):**
1. Judge Agent for evaluation
2. Evaluation loop with retry
3. Confidence scoring

---

**Created:** 2026-02-05
**Status:** Ready to start Phase 1 implementation
