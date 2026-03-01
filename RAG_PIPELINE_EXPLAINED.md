# RAG Pipeline: Complete Explanation

## Your 3 Questions Answered

### Q1: How does the current RAG pipeline work exactly?

**Answer**: The RAG pipeline uses a HYBRID system (Qdrant + Doltgres) but is **CURRENTLY DISABLED** in the default agent.

```
┌────────────────────────────────────────────────────────────┐
│                   RAG PIPELINE FLOW                         │
└────────────────────────────────────────────────────────────┘

User Query: "Show me customers from Germany"
    ↓
├─ Generate Embedding (OpenAI via OpenRouter)
│  → Vector: [0.123, -0.456, 0.789, ..., 0.321] (1536D)
│
├─ Search Qdrant (Vector Similarity)
│  → Find: 3 similar queries (scores: 0.92, 0.87, 0.81)
│  → Returns: Qdrant Point IDs
│
├─ Enrich from Doltgres (Full Metadata)
│  → For each Point ID, fetch:
│     - Question: "Show customers from specific country"
│     - Query: "SELECT * FROM customers WHERE country = ?"
│     - Summary: "Filters by country column"
│     - Notes: "Country is case-sensitive"
│
└─ Return to Agent
   → Agent sees past similar queries
   → Adapts pattern for current query
   → Generates better SQL faster
```

**Technology Stack:**
- **Qdrant**: Fast vector similarity search (cosine distance)
- **Doltgres**: Full metadata storage + version control
- **OpenAI Embeddings**: text-embedding-3-small (1536 dimensions)
- **Hybrid Link**: `qdrant_point_id` column links both databases

---

### Q2: How is it working with the system?

**Answer**: RAG is **PARTIALLY DISABLED** due to Virtual Table conflicts.

#### Current Status

| Component | Status | Reason |
|-----------|--------|--------|
| **HybridKnowledge** | ✅ Implemented | Qdrant + Doltgres working |
| **RAG Search** | ❌ **DISABLED** | Conflicts with Gmail/Slack detection |
| **Query Saving** | ✅ Works | Manual confirmation only |
| **Auto-Save** | ❌ Not implemented | Requires user confirmation |

#### Why Disabled?

From `agents/sql/sql_agent.py:442-445`:

```python
# TEMPORARILY DISABLED: Knowledge base search was overriding
# virtual table detection. The KB only has e-commerce data,
# so it was making agent say "I only work with e-commerce"
search_knowledge=False
```

**Problem:**
```
User: "Show me emails"
    ↓
Agent searches KB (only has Northwind data)
    ↓
KB returns: Nothing relevant
    ↓
Agent concludes: "I only work with Northwind data"
    ↓
❌ Misses Virtual Table (gmail_emails)
```

**Solution (Not Implemented Yet):**
```
User: "Show me emails"
    ↓
STEP 1: Check keywords FIRST
    ├─ "emails" detected → Skip KB search
    └─ Use Virtual Table directly
    ↓
STEP 2: For non-virtual queries
    ├─ Search KB (Northwind patterns)
    └─ Generate SQL using patterns
```

---

### Q3: Does user need to manually say "save this query"?

**Answer**: **YES - Manual confirmation required.**

#### Current Flow

```
┌─────────────────────────────────────────────────────────────┐
│ STEP 1: Query Executed Successfully                         │
└─────────────────────────────────────────────────────────────┘
Agent: "Here are 11 customers from Germany"
[Shows table]
    ↓
┌─────────────────────────────────────────────────────────────┐
│ STEP 2: Agent Asks User                                     │
└─────────────────────────────────────────────────────────────┘
Agent: "Are you satisfied with this result?
        Would you like me to save this query to the
        knowledge base for future reference?"
    ↓
┌─────────────────────────────────────────────────────────────┐
│ STEP 3: User Must Confirm                                   │
└─────────────────────────────────────────────────────────────┘
User: "Yes, save it" ← MANUAL CONFIRMATION REQUIRED
      OR
      "No, don't save"
    ↓
┌─────────────────────────────────────────────────────────────┐
│ STEP 4: Agent Calls save_validated_query()                 │
└─────────────────────────────────────────────────────────────┘
save_validated_query(
    name="Customers from Germany",
    question="Show me customers from Germany",
    query="SELECT * FROM northwind.customers WHERE country='Germany'",
    summary="Filters customers by country",
    notes="Case-sensitive country name"
)
    ↓
┌─────────────────────────────────────────────────────────────┐
│ STEP 5: Saved to HybridKnowledge                            │
└─────────────────────────────────────────────────────────────┘
├─ Generate embedding
├─ Save to Qdrant (vector)
├─ Save to Doltgres (metadata)
└─ Dolt commit: "Saved query: Customers from Germany"
```

#### Why Manual Confirmation?

**Pros:**
- ✅ User controls KB quality
- ✅ Only good queries saved
- ✅ User reviews results first
- ✅ Explicit feedback loop

**Cons:**
- ❌ Extra step for user
- ❌ Slower KB growth
- ❌ Some good queries not saved
- ❌ Requires user engagement

---

## Visual Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    USER INTERACTION                          │
└─────────────────────────────────────────────────────────────┘
    │
    │ 1. User asks: "Show customers from Germany"
    ↓
┌─────────────────────────────────────────────────────────────┐
│                       SQL AGENT                              │
│  ┌───────────────────────────────────────────────────────┐  │
│  │ IF search_knowledge=True:  ← Currently FALSE!         │  │
│  │   → Search HybridKnowledge for similar queries        │  │
│  │   → Use patterns to generate better SQL               │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
    │
    │ 2. Generates: SELECT * FROM northwind.customers WHERE country='Germany'
    ↓
┌─────────────────────────────────────────────────────────────┐
│                       DOLTGRES                               │
│  Executes query → Returns 11 customers                      │
└─────────────────────────────────────────────────────────────┘
    │
    │ 3. Returns results to user
    ↓
┌─────────────────────────────────────────────────────────────┐
│                    USER CONFIRMATION                         │
│  Agent asks: "Save this query?"                             │
│  User replies: "Yes" ← MANUAL!                              │
└─────────────────────────────────────────────────────────────┘
    │
    │ 4. Agent calls save_validated_query()
    ↓
┌─────────────────────────────────────────────────────────────┐
│                   HYBRID KNOWLEDGE                           │
│                                                              │
│  ┌──────────────────┐        ┌──────────────────┐          │
│  │    QDRANT        │        │    DOLTGRES      │          │
│  │  (Vectors)       │◄──────►│   (Metadata)     │          │
│  │                  │  Link  │                  │          │
│  │ Point: uuid-123  │        │ qdrant_point_id: │          │
│  │ Vector: [0.1...] │        │   uuid-123       │          │
│  │ Payload: {name}  │        │ meta_data: {...} │          │
│  └──────────────────┘        └──────────────────┘          │
│                                       │                     │
│                                       ↓                     │
│                              ┌─────────────────┐            │
│                              │   dolt_log      │            │
│                              │ "Saved query:..." │          │
│                              └─────────────────┘            │
└─────────────────────────────────────────────────────────────┘
```

---

## How to Improve: Enable Auto-Save

### Option 1: Auto-save ALL successful queries

```python
# After query execution
if query_successful and row_count > 0:
    auto_save_query()  # No user confirmation
```

**Pros**: Fast KB growth, no user interaction
**Cons**: May save bad queries

---

### Option 2: Smart Auto-save (Recommended)

```python
# Auto-save if:
# 1. Query successful
# 2. Returned 1+ rows
# 3. Similar query not in KB (avoid duplicates)
# 4. User hasn't opted out

if should_auto_save(query, results, user_preferences):
    auto_save_query()
    notify_user("Query auto-saved to knowledge base")
```

**Pros**: Balanced approach, quality control
**Cons**: Needs user preference management

---

### Option 3: Hybrid (Best UX)

```python
# First time
Agent: "Great query! I can auto-save successful queries
        for you. Would you like me to do that?"

User: "Yes, always auto-save"  ← Saved to user preferences

# From now on
# All successful queries auto-saved for this user
# Can toggle off anytime
```

**Pros**: User control + convenience
**Cons**: Requires preference storage

---

## Current Limitations

❌ **RAG Search Disabled**: Not learning from past queries
❌ **Manual Save Only**: Requires user confirmation every time
❌ **No Auto-Learning**: KB grows slowly
❌ **Virtual Table Conflict**: RAG interferes with Gmail/Slack

---

## Recommended Next Steps

1. **Fix Virtual Table Detection**
   - Check keywords BEFORE KB search
   - Enable RAG for non-virtual queries only

2. **Implement Smart Auto-Save**
   - Auto-save successful SELECT queries
   - Add quality threshold (e.g., >1 rows returned)
   - Check for duplicates before saving

3. **Enable RAG Search**
   - Set `search_knowledge=True`
   - Test with both Northwind and Virtual tables
   - Monitor KB quality

4. **Add External Data Caching** (Your idea!)
   - Cache Gmail/Slack with embeddings
   - Enable semantic search across all data
   - Version control for external data snapshots

---

## Testing RAG (When Enabled)

### Test 1: Query Without RAG
```
User: "Show customers from France"
Agent: Generates SQL from scratch (5-10 seconds)
```

### Test 2: Query With RAG
```
User: "Show customers from France"
Agent: Finds similar query in KB (0.94 similarity)
       "Previous query for Germany: SELECT * FROM customers WHERE country='Germany'"
       Adapts pattern: SELECT * FROM customers WHERE country='France'
Result: Faster (2-3 seconds), more accurate
```

### Test 3: Save Query
```
User: "Show customers from France"
Agent: Returns 14 French customers
Agent: "Save this query?"
User: "Yes"
✅ Saved! Next time someone asks about country filtering,
    this pattern will be found
```

---

## Summary

| Question | Answer |
|----------|--------|
| **How does RAG work?** | Hybrid: Qdrant (vectors) + Doltgres (metadata) |
| **Is it enabled?** | ❌ NO - Disabled due to Virtual Table conflicts |
| **Manual save?** | ✅ YES - Requires user confirmation every time |
| **Auto-save possible?** | ✅ YES - Easy to implement (see guide) |
| **External data RAG?** | 💡 **Your idea!** - Possible and recommended |

---

**Bottom Line**: RAG is implemented but disabled. Manual save is required. Both can be improved! 🚀
