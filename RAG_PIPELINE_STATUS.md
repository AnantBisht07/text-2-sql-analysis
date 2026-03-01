# RAG Pipeline Status Report

## Current Status: ⚠️ Partially Working but Disabled

### Knowledge Base Stats
```
Total Entries: 0
Unique Queries: 0
Status: EMPTY - No queries have been saved yet
```

### What's Working ✅

1. **Knowledge Base Infrastructure**
   - Table exists: `ai.sql_agent_knowledge`
   - Vector embeddings ready (1536 dimensions)
   - Content storage functional
   - PgVector hybrid search configured

2. **Save Function Available**
   - Tool: `save_validated_query`
   - Available to agent
   - Can save SELECT queries only
   - Stores: name, question, query, summary, notes

3. **Agent Capabilities**
   - Agent has access to knowledge base
   - Agent configured with save tool
   - System message instructs agent to ask users

---

### What's NOT Working ❌

1. **Knowledge Search DISABLED**
   ```python
   search_knowledge=False  # Line 637 in sql_agent.py
   ```
   - Agent does NOT search knowledge base before generating SQL
   - Past queries are NOT being retrieved
   - Learning loop is incomplete

2. **No Queries Saved Yet**
   - Database shows 0 entries
   - Users haven't been prompted to save queries
   - Or users said "no" when asked

3. **Manual Save Process**
   - Agent must ASK user: "Would you like to save this query?"
   - User must explicitly say "yes"
   - Not automatic (by design)

---

## How RAG Should Work (When Enabled)

### The Learning Loop

```
1. User asks: "Show me top customers by revenue"
   ↓
2. Agent searches knowledge base for similar queries
   ↓
3. No match found → Agent generates new SQL
   ↓
4. Query executes successfully
   ↓
5. Agent asks: "Would you like to save this query?"
   ↓
6. User says: "yes"
   ↓
7. Query saved to knowledge base with embeddings
   ↓
8. Next time similar question → Agent finds saved query ✅
```

### Why It's Currently Disabled

**Reason:** Virtual table detection conflicts with knowledge base search.

**From line 637:**
```python
search_knowledge=False,  # Disabled to avoid overriding virtual table detection
```

**The Problem:**
- Knowledge base only has e-commerce data
- When enabled, agent searches KB for ALL queries
- KB has no virtual table examples
- Agent would say "I only work with e-commerce data" for email queries

**Comment in code (line 395-397):**
```python
# TEMPORARILY DISABLED: Knowledge base search was overriding virtual table detection
# The KB only has e-commerce data, so it was making agent say "I only work with e-commerce"
# TODO: Make this conditional - enable for PostgreSQL queries, disable for virtual table queries
```

---

## Testing RAG Functionality

### Test 1: Try to Save a Query

```bash
TOKEN="your-token"

# Step 1: Execute a query
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Project-ID: test-project" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Show me total revenue by customer, top 10",
    "session_id": "test-session-1"
  }'

# Agent should respond with SQL results and ask:
# "Would you like me to save this query to the knowledge base?"

# Step 2: Respond "yes" to save
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Project-ID: test-project" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "yes, save it",
    "session_id": "test-session-1"
  }'

# Check if saved:
docker-compose exec pgvector-1 psql -U ai -d ai -c "SELECT COUNT(*) FROM ai.sql_agent_knowledge;"
```

### Test 2: Check Vector Embeddings

```sql
-- View saved queries with embeddings
SELECT 
  name,
  content,
  vector_dims(embedding) as embedding_dims,
  created_at
FROM ai.sql_agent_knowledge
ORDER BY created_at DESC
LIMIT 5;
```

---

## Why Knowledge Base is Empty

**Possible Reasons:**

1. **Users haven't saved queries yet**
   - Agent asks "Would you like to save?"
   - User doesn't respond or says "no"

2. **Only testing virtual tables**
   - Virtual table queries (emails, Slack) don't get saved
   - Only PostgreSQL queries can be saved
   - Knowledge base only learns from e-commerce queries

3. **Search disabled = No learning prompts**
   - Since search_knowledge=False
   - Agent might not be prompting users to save

---

## How to Enable Full RAG Pipeline

### Option 1: Conditional Knowledge Search (Recommended)

Enable KB search only for PostgreSQL queries, disable for virtual tables:

```python
# In sql_agent.py - create_sql_agent_with_access_token()

# Detect if query is for virtual table
def is_virtual_table_query(message):
    keywords = ['email', 'gmail', 'slack', 'inbox', 'sent']
    return any(k in message.lower() for k in keywords)

# Before agent.run(), check query type:
if is_virtual_table_query(user_message):
    # Disable KB search for this query
    agent.search_knowledge = False
else:
    # Enable KB search for PostgreSQL queries
    agent.search_knowledge = True
```

### Option 2: Populate KB with Virtual Table Examples

Add example virtual table queries to knowledge base:

```python
sql_agent_knowledge.add_content(
    name="Gmail - Fetch Latest Emails",
    text_content=json.dumps({
        "question": "Show me my latest emails",
        "query": "SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 10",
        "summary": "Fetches most recent emails from Gmail",
        "notes": "Uses virtual table gmail_emails via MCP"
    }),
    reader=TextReader()
)
```

### Option 3: Enable Globally (Not Recommended)

```python
# In sql_agent.py line 637
search_knowledge=True,  # Enable for all queries
```

**Downside:** Will cause "I only work with e-commerce" responses for virtual table queries.

---

## Verification Commands

### Check Knowledge Base Content
```bash
docker-compose exec pgvector-1 psql -U ai -d ai -c "
SELECT 
  COUNT(*) as total_queries,
  COUNT(CASE WHEN content LIKE '%gmail%' THEN 1 END) as virtual_queries,
  COUNT(CASE WHEN content LIKE '%customers%' OR content LIKE '%orders%' THEN 1 END) as ecommerce_queries
FROM ai.sql_agent_knowledge;
"
```

### Check Recent Saves
```bash
docker-compose exec pgvector-1 psql -U ai -d ai -c "
SELECT name, created_at, meta_data
FROM ai.sql_agent_knowledge
ORDER BY created_at DESC
LIMIT 5;
"
```

### Check Agent Logs for Save Attempts
```bash
docker logs text2sql-app 2>&1 | grep -i "save.*query\|knowledge"
```

---

## Summary

| Component | Status | Notes |
|-----------|--------|-------|
| Knowledge Base Table | ✅ Working | `ai.sql_agent_knowledge` exists |
| Vector Embeddings | ✅ Working | PgVector configured |
| Save Function | ✅ Available | `save_validated_query` tool |
| Agent Integration | ✅ Configured | Agent has KB and save tool |
| Search Functionality | ❌ Disabled | `search_knowledge=False` |
| Learning Loop | ⚠️ Partial | Can save but doesn't search |
| Saved Queries | ❌ Empty | 0 entries in database |

**Recommendation:** Implement Option 1 (Conditional KB Search) to enable full RAG pipeline for PostgreSQL queries while keeping virtual table queries working correctly.

---

**Last Checked:** 2026-01-28
**Knowledge Base Entries:** 0
**Status:** Infrastructure ready, learning disabled
