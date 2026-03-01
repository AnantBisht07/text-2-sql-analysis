# How to Enable Automatic RAG Saving

## Current State

- **RAG Search**: DISABLED (`search_knowledge=False`)
- **Query Saving**: MANUAL (requires user confirmation)

## To Enable Automatic RAG

### Step 1: Enable Knowledge Base Search

**File**: `agents/sql/sql_agent.py`
**Line**: 445

Change:
```python
search_knowledge=False,  # Currently disabled
```

To:
```python
search_knowledge=True,  # Enable RAG search
```

**Impact:**
- Agent will search knowledge base before generating SQL
- Will find similar past queries
- Will learn from patterns

---

### Step 2: Enable Auto-Save (Optional)

**Create**: `agents/sql/auto_save_wrapper.py`

```python
"""
Auto-save wrapper that automatically saves successful queries.
"""

from agents.sql.sql_agent import save_validated_query

def auto_save_on_success(agent_response, user_query, generated_sql):
    """
    Automatically save query if execution was successful.

    Criteria for auto-save:
    - Query executed without errors
    - Returned at least 1 row
    - Is a SELECT query
    """

    if (
        agent_response.get("success") and
        agent_response.get("row_count", 0) > 0 and
        generated_sql.lower().strip().startswith("select")
    ):
        # Auto-save!
        save_validated_query(
            name=f"Auto-saved: {user_query[:50]}",
            question=user_query,
            query=generated_sql,
            summary=f"Auto-saved query that returned {agent_response['row_count']} rows",
            notes="Automatically saved after successful execution"
        )
```

**Integrate in**: `api/v1/chat.py`

```python
# After SQL execution
if response.success:
    auto_save_on_success(response, user_message, executed_sql)
```

---

### Step 3: Hybrid Approach (Recommended)

**Ask user once, remember preference:**

```python
# On first successful query
Agent: "This query worked great! Would you like me to:
        1. Save this query
        2. Always auto-save successful queries
        3. Ask me each time"

User: "Always auto-save"  ← Stored in user preferences

# From now on: Auto-save all successful queries for this user
```

---

## Testing Auto-Save

### Test 1: Execute Query
```json
POST /api/v1/chat
{
    "message": "Show me all customers",
    "project_id": "test",
    "user_id": "user-123"
}
```

**Expected**: Query auto-saved to knowledge base

### Test 2: Search Finds It
```json
POST /api/v1/chat
{
    "message": "List customers",
    "project_id": "test",
    "user_id": "user-123"
}
```

**Expected**: Agent finds previous query in KB and reuses pattern

---

## Benefits of Auto-Save

✅ **Faster Learning**: KB grows automatically
✅ **Better Results**: More examples = better query generation
✅ **User Convenience**: No manual confirmation needed
✅ **Pattern Recognition**: Agent learns query patterns automatically

---

## Potential Issues

⚠️ **KB Pollution**: Bad queries might be saved
   **Solution**: Add quality threshold (e.g., only save if score > 0.8)

⚠️ **Storage Growth**: KB grows quickly
   **Solution**: Add cleanup for old/unused queries

⚠️ **Duplicate Queries**: Same query saved multiple times
   **Solution**: `skip_if_exists=True` already handles this

---

## Monitoring

### Check KB Growth
```sql
SELECT
    COUNT(*) as total_queries,
    COUNT(DISTINCT project_id) as projects,
    DATE(created_at) as date
FROM ai.sql_agent_knowledge
GROUP BY DATE(created_at)
ORDER BY date DESC
LIMIT 7;
```

### Check RAG Quality
```sql
-- Find most reused queries
SELECT
    meta_data->>'question' as question,
    COUNT(*) as times_found
FROM ai.sql_agent_knowledge
GROUP BY meta_data->>'question'
ORDER BY times_found DESC
LIMIT 10;
```
