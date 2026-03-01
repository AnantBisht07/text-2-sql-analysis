# Full Content Storage & Recent Query Saving Guide

## Overview

This guide explains the new features for storing **full result content** (not just summaries) in the knowledge base vector database, and saving recent queries for future reference.

## What Changed?

### Before (Option 1 & 2 - Rejected)
- ❌ Only saved `result_summary` (brief text) to vector DB
- ❌ Limited deep analysis capabilities
- ❌ Lost valuable detailed information

### After (Option 3 - Implemented ✓)
- ✅ Save **full content** to `full_result` field
- ✅ Generate embeddings from full content (better semantic search)
- ✅ Save recent queries to KB automatically
- ✅ Keep `result_summary` for quick previews
- ✅ Retain all detailed data for deep analysis

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Integration KB Manager                    │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  save_action()                                                │
│  ├─ result_summary: "10 emails found"  [brief]               │
│  └─ full_result: "<full JSON data...>" [complete]            │
│                                                               │
│  Embedding Generation:                                        │
│  ├─ Uses full_result (if provided)                           │
│  ├─ Fallback to result_summary                               │
│  └─ Better semantic search quality                           │
│                                                               │
│  save_recent_query()                                          │
│  ├─ Automatically saves user queries                         │
│  ├─ Tags with 'recent_query' category                        │
│  └─ Enables query history & learning                         │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```

## Database Schema

### New Column: `full_result`

```sql
-- All integration KB tables now have:
CREATE TABLE gmail_integration_knowledge (
    id SERIAL PRIMARY KEY,
    action TEXT NOT NULL,
    use_case TEXT NOT NULL,
    params JSONB NOT NULL,

    -- Results (NEW!)
    result_summary TEXT,           -- Brief summary (e.g., "10 emails found")
    full_result TEXT,              -- FULL CONTENT (e.g., complete JSON data)

    -- Performance & metadata...
    success_count INT DEFAULT 1,
    categories TEXT[],
    embedding vector(1536),        -- Generated from full_result!
    ...
);
```

## Usage Examples

### 1. Save Action with Full Content

```python
from integrations.kb_manager import IntegrationKBManager
from integrations.registry import get_integration

# Initialize manager
integration = get_integration("gmail")
kb_manager = IntegrationKBManager(integration)

# Save with FULL CONTENT
kb_manager.save_action(
    action="GMAIL_FETCH_EMAILS",
    use_case="Fetch emails from last week about project updates",
    params={"q": "after:2026/02/09 subject:project", "max_results": 10},

    # Option 3: Save both summary AND full content
    result_summary="Found 10 emails from last week",  # Brief preview
    full_result=json.dumps({                          # Full data (NEW!)
        "emails": [
            {"id": "abc123", "subject": "Project Update", "body": "..."},
            {"id": "def456", "subject": "Project Meeting", "body": "..."},
            # ... all 10 emails with complete data
        ],
        "total": 10,
        "metadata": {"fetch_time_ms": 234}
    }),

    response_time_ms=234,
    categories=["search", "recent"],
    user_id="user_123"
)
```

### 2. Save Recent Query (Convenience Method)

```python
# Automatically save user's recent query
kb_manager.save_recent_query(
    user_query="Show me emails from Bob about the Q1 report",
    action="GMAIL_FETCH_EMAILS",
    params={"q": "from:bob subject:Q1 report", "max_results": 5},

    result_summary="5 emails found from Bob",
    full_result=json.dumps({
        "emails": [...],  # Complete email data
        "total": 5
    }),

    response_time_ms=187,
    user_id="user_123"
)

# This automatically:
# - Tags with 'recent_query' category
# - Uses user_query as the use_case
# - Adds timestamp to notes
```

### 3. Search with Full Content Context

```python
# Search now uses full content for better semantic matching
results = kb_manager.search(
    query="emails about budget from last month",
    limit=5,
    category_filter=["recent_query"]
)

for result in results:
    print(f"Use Case: {result['use_case']}")
    print(f"Summary: {result['result_summary']}")

    # Access full content if needed for deep analysis
    if result.get('full_result'):
        full_data = json.loads(result['full_result'])
        print(f"Total emails in full data: {len(full_data['emails'])}")
```

### 4. Integration with Deep Analysis

```python
# In deep_analysis_agent.py or orchestrator.py

# After running deep analysis, save to KB
from integrations.kb_manager import IntegrationKBManager
from integrations.registry import get_integration

# Get KB manager
integration = get_integration("google_analytics_4")
kb_manager = IntegrationKBManager(integration)

# Save deep analysis results
kb_manager.save_action(
    action="GA4_DEEP_ANALYSIS",
    use_case=user_query,  # e.g., "Analyze website traffic trends"
    params={"analysis_type": "deep", "insights_count": 200},

    # Summary for quick view
    result_summary=f"Generated {len(insights)} insights across {len(dimensions)} dimensions",

    # FULL CONTENT for vector search & deep learning
    full_result=json.dumps({
        "meta_analysis": {
            "query_coverage": "50 template + 8 custom queries",
            "data_strengths": [...],
            "critical_findings": [...],
            "action_plan": [...]
        },
        "insights": insights,  # All 200+ insights
        "dimensional_results": dimensional_results,
        "custom_queries": custom_queries
    }),

    categories=["deep_analysis", "ga4"],
    user_id=user_id
)

# Save as recent query for user history
kb_manager.save_recent_query(
    user_query=user_query,
    action="GA4_DEEP_ANALYSIS",
    params={"analysis_type": "deep"},
    result_summary="Deep analysis with 200 insights",
    full_result=full_insights_json,
    user_id=user_id
)
```

## Migration

### Run the migration to add `full_result` column:

```bash
# PostgreSQL
psql -U postgres -d your_database -f integrations/migrations/add_full_result_column.sql

# Or using Python
python -c "
from db.demo_db import demo_db
with open('integrations/migrations/add_full_result_column.sql') as f:
    with demo_db.Session() as session:
        session.execute(f.read())
        session.commit()
"
```

## Benefits

### 1. Better Semantic Search
- Embeddings generated from **full content** (not just summary)
- More accurate matching for complex queries
- Better context understanding

### 2. Deep Analysis Support
- Store complete analysis results
- Enable future learning from past insights
- Build comprehensive knowledge base

### 3. Query History
- Track what users are asking
- Learn from successful query patterns
- Improve query suggestions

### 4. Backward Compatible
- `result_summary` still works
- `full_result` is optional
- Gradual migration supported

## Performance Considerations

### Embedding Generation
- **Cost**: Full content = more tokens → higher cost
- **Quality**: Better embeddings → better search
- **Recommendation**: Use full content for important queries, summary for routine ones

### Storage
- TEXT columns in PostgreSQL handle large content efficiently
- Vector index size remains constant (1536 dimensions)
- Consider archiving old entries if storage becomes an issue

### Search Performance
- Hybrid search (semantic + keyword) unchanged
- Full-text search index updated to include `full_result`
- Performance impact: negligible

## Best Practices

### When to use `full_result`:
✅ Deep analysis results (200+ insights)
✅ Critical business queries
✅ Complex multi-dimensional data
✅ Learning & training scenarios

### When `result_summary` is enough:
✅ Simple queries (e.g., "count emails")
✅ Quick lookups
✅ High-frequency routine operations

### Recent Query Saving:
✅ Save after successful execution
✅ Include response time for performance tracking
✅ Tag appropriately for easy filtering

## Testing

```python
# Test full content saving
from integrations.kb_manager import IntegrationKBManager
from integrations.registry import get_integration

integration = get_integration("gmail")
kb_manager = IntegrationKBManager(integration)

# Test 1: Save with full content
result = kb_manager.save_action(
    action="TEST_ACTION",
    use_case="Testing full content storage",
    params={"test": True},
    result_summary="Test summary",
    full_result="This is the full content with lots of details..."
)
print(f"Save successful: {result}")

# Test 2: Search should find it
results = kb_manager.search("full content", limit=1)
assert len(results) > 0
assert results[0]['result_summary'] == "Test summary"

# Test 3: Save recent query
result = kb_manager.save_recent_query(
    user_query="Test recent query",
    action="TEST_ACTION",
    params={"test": True},
    result_summary="Test",
    full_result="Full test data"
)
print(f"Recent query saved: {result}")

print("[OK] All tests passed!")
```

## Summary

**Option 3 Implementation Complete:**
- ✅ Added `full_result` column to all integration KB tables
- ✅ Modified `save_action()` to accept and store full content
- ✅ Updated embedding generation to use full content
- ✅ Added `save_recent_query()` convenience method
- ✅ Maintained backward compatibility with `result_summary`
- ✅ Migration script provided

**Key Change:**
```python
# Before (Options 1 & 2)
embedding_text = f"{use_case} {action} {result_summary} {notes}"

# After (Option 3 - IMPLEMENTED)
content_for_embedding = full_result or result_summary or ""
embedding_text = f"{use_case} {action} {content_for_embedding} {notes}"
```

Vector DB now saves **full content**, not just summaries! 🎉
