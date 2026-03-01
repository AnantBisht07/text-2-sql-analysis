# Test RAG Fix: Before vs After

## What Was Changed

### File: `agents/sql/sql_agent.py`

**Change 1 (Line ~206-215):** Updated workflow instructions
- Added warning to check keywords BEFORE KB search
- Changed "ALWAYS search KB" to conditional search
- Clarified that virtual tables are NOT in KB

**Change 2 (Line 445):** Re-enabled RAG
```python
# Before
search_knowledge=False  # Disabled

# After
search_knowledge=True  # RE-ENABLED with fixed logic
```

---

## Test Cases

### Test 1: Virtual Table Query (Should NOT Search KB)

**Input:**
```json
POST http://localhost:8001/api/v1/chat
{
    "project_id": "anant-test-114",
    "user_id": "6970d71ded6a259a9d28ec55",
    "message": "Show me my unread emails",
    "session_id": "test-rag-fix-001"
}
```

**Expected Behavior:**
```
1. Agent sees "emails" keyword
2. Agent recognizes: This is VIRTUAL TABLE query
3. Agent SKIPS knowledge base search
4. Agent generates: SELECT * FROM gmail_emails WHERE is_unread=true
5. Agent executes via VirtualSQLTools
6. ✅ SUCCESS: Returns emails (no "I only work with..." error)
```

**Before Fix:**
```
❌ Agent searched KB → Found nothing → Said "I only work with e-commerce"
```

**After Fix:**
```
✅ Agent checks keywords → Detects "emails" → Skips KB → Uses virtual table
```

---

### Test 2: Northwind Query (SHOULD Search KB)

**Input:**
```json
POST http://localhost:8001/api/v1/chat
{
    "project_id": "anant-test-114",
    "user_id": "6970d71ded6a259a9d28ec55",
    "message": "Show me customers from Germany",
    "session_id": "test-rag-fix-002"
}
```

**Expected Behavior:**
```
1. Agent sees "customers from Germany"
2. No virtual table keywords detected
3. Agent SEARCHES knowledge base (RAG enabled!)
4. KB returns: Similar queries (if any)
5. Agent generates: SELECT * FROM northwind.customers WHERE country='Germany'
6. ✅ SUCCESS: Returns German customers + learns from KB
```

**Before Fix:**
```
⚠️ RAG was disabled → Agent generated SQL from scratch (no learning)
```

**After Fix:**
```
✅ RAG is enabled → Agent searches KB → Uses patterns → Learns from past queries
```

---

### Test 3: Save Query (Manual Confirmation)

**Input:**
```json
POST http://localhost:8001/api/v1/chat
{
    "message": "Show me products that cost more than $50",
    "session_id": "test-rag-fix-003"
}
```

**Expected Flow:**
```
1. Agent generates: SELECT * FROM northwind.products WHERE unit_price > 50
2. Agent executes query
3. Agent returns: 38 products
4. Agent asks: "Would you like me to save this query to knowledge base?"
5. User replies: "Yes, save it"
6. Agent calls: save_validated_query(...)
7. ✅ Query saved to HybridKnowledge (Qdrant + Doltgres)
```

---

### Test 4: Northwind + KB Learning

**Setup:** First save a query
```json
// Query 1
{"message": "Show customers from France"}
// Agent returns 14 French customers
// User confirms: "Yes, save it"
// ✅ Saved to KB
```

**Test:** Ask similar question
```json
// Query 2
{"message": "Show customers from Spain"}
```

**Expected Behavior:**
```
1. Agent searches KB
2. KB finds: Previous query about France (0.91 similarity)
   Pattern: "SELECT * FROM northwind.customers WHERE country = 'France'"
3. Agent adapts pattern: Replace 'France' with 'Spain'
4. ✅ Faster + More accurate (learned from KB!)
```

---

### Test 5: Slack Query (Virtual Table)

**Input:**
```json
POST http://localhost:8001/api/v1/chat
{
    "message": "Show latest Slack messages",
    "session_id": "test-rag-fix-005"
}
```

**Expected Behavior:**
```
1. Agent sees "Slack" keyword
2. Agent SKIPS KB search (virtual table)
3. Agent generates: SELECT * FROM slack_messages ORDER BY ts DESC LIMIT 10
4. ✅ SUCCESS: Uses virtual table
```

---

## How to Test

### Quick Test Script

```bash
# Test 1: Virtual Table (should work now!)
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "anant-test-114",
    "user_id": "6970d71ded6a259a9d28ec55",
    "message": "Show my unread emails",
    "session_id": "test-virtual-table"
  }'

# Expected: Should use gmail_emails table (not say "I only work with...")

# Test 2: Northwind with RAG
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "anant-test-114",
    "user_id": "6970d71ded6a259a9d28ec55",
    "message": "Show customers from Germany",
    "session_id": "test-rag-enabled"
  }'

# Expected: Should query northwind.customers (RAG helps if similar queries exist)
```

---

## Success Criteria

✅ **Test 1**: Virtual table queries work (no "I only work with e-commerce")
✅ **Test 2**: Northwind queries search KB (RAG enabled)
✅ **Test 3**: Queries can be saved manually (user confirmation)
✅ **Test 4**: Agent learns from saved queries (KB patterns)
✅ **Test 5**: Both virtual and internal queries work in same session

---

## Monitoring

### Check if RAG is working:

```python
# In Python console or test script:
docker exec text2sql-app python -c "
from agents.sql.sql_agent import sql_agent

# Check if search_knowledge is enabled
import inspect
source = inspect.getsource(sql_agent.__class__)
print('search_knowledge enabled:', 'search_knowledge=True' in source)
"
```

### Check KB contents:

```sql
-- How many queries in KB?
SELECT COUNT(*) FROM ai.sql_agent_knowledge;

-- What queries are saved?
SELECT
    name,
    meta_data->>'question' as question,
    created_at
FROM ai.sql_agent_knowledge
ORDER BY created_at DESC
LIMIT 10;
```

---

## Expected Results Summary

| Test | Before Fix | After Fix |
|------|------------|-----------|
| Email query | ❌ "I only work with e-commerce" | ✅ Uses gmail_emails |
| Slack query | ❌ "I only work with e-commerce" | ✅ Uses slack_messages |
| Northwind query | ⚠️ Works but no learning (RAG off) | ✅ Works + learns (RAG on) |
| Save query | ✅ Works | ✅ Works (no change) |
| KB search | ❌ Disabled | ✅ Enabled (conditional) |

---

## If Tests Fail

### Symptom 1: Still says "I only work with e-commerce"
**Cause:** System message not updated or container not restarted
**Fix:** Restart container: `docker restart text2sql-app`

### Symptom 2: Virtual tables not working
**Cause:** VirtualSQLTools not configured
**Fix:** Check that ComposeIO toolkit is set up

### Symptom 3: RAG not learning
**Cause:** search_knowledge still False or KB is empty
**Fix:**
1. Verify: `search_knowledge=True` in code
2. Save some queries to KB first
3. Test with similar questions

---

## Rollback (If Needed)

If the fix causes issues, revert:

```bash
cd text-2-sql_openanalyst-main

# Restore original (RAG disabled)
git checkout agents/sql/sql_agent.py

# Restart
docker restart text2sql-app
```

---

**Try Test 1 first - it's the key test that was failing before!** 🎯
