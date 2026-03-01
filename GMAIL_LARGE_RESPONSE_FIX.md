# Gmail Large Response Fix

## Issue Summary

**Error:** `500 Internal Server Error - Provider returned error`

**Root Cause:** Gmail queries without LIMIT clause returned huge responses (563KB+), which got truncated mid-JSON, causing parse failures and LLM errors.

**Date Fixed:** 2026-01-28

---

## The Problem

### What Happened

1. User query: "search for emails containing the word attachment in their subject or body"
2. SQL generated: `SELECT subject, sender, date, snippet FROM gmail_emails WHERE subject LIKE '%attachment%' OR body LIKE '%attachment%'`
3. **No LIMIT clause** → Gmail API returned ALL matching emails (could be hundreds)
4. Response size: **563,420 characters** (563KB of JSON)
5. Truncated to 100,000 chars → **Invalid JSON** (cut mid-structure)
6. JSON parser failed → LLM received malformed data → **Provider error**

### Error Logs

```
WARNING  Response truncated from 563420 to 100000 chars
ERROR    Failed to parse MCP result as JSON: Invalid control character at: line 524 column 269 (char 100000)
ERROR    Provider returned error
```

---

## The Solution

### Two Fixes Applied

#### Fix 1: Proper Truncation Handling

**File:** [tools/compose_io_toolkit.py](tools/compose_io_toolkit.py) (lines 299-309)

**Before:**
```python
if len(clean_result) > MAX_RESPONSE_CHARS:
    truncated = clean_result[:MAX_RESPONSE_CHARS]  # ❌ Cuts mid-JSON
    logger.warning(f"Response truncated...")
    return truncated + "\n\n... [RESPONSE TRUNCATED]"  # ❌ Invalid JSON
```

**After:**
```python
if len(clean_result) > MAX_RESPONSE_CHARS:
    logger.warning(f"Response truncated from {len(clean_result)} to {MAX_RESPONSE_CHARS} chars")
    # ✅ Return valid JSON error message
    return json.dumps({
        "error": "Response too large",
        "message": f"Response size: {len(clean_result)} chars (limit: {MAX_RESPONSE_CHARS})",
        "suggestion": "Try reducing max_results parameter or refining your query",
        "original_size_bytes": len(clean_result)
    }, indent=2)
```

**Why This Helps:**
- Returns valid JSON instead of truncated garbage
- Agent can understand the error and adjust
- LLM receives clean, parseable response

#### Fix 2: Default LIMIT for Virtual Tables

**File:** [core/virtual_db/executor.py](core/virtual_db/executor.py) (lines 272-280, 340-349)

**Before:**
```python
# Add LIMIT as max_results
if limit is not None and 'limit' in arg_mapping:
    params[arg_mapping['limit']] = limit
# ❌ If no LIMIT → no max_results → Gmail returns EVERYTHING
```

**After:**
```python
# Add LIMIT as max_results
if 'limit' in arg_mapping:
    if limit is not None:
        params[arg_mapping['limit']] = limit
    else:
        # ✅ Default to 5 results if no LIMIT specified
        params[arg_mapping['limit']] = 5
        logger.info(f"No LIMIT specified, defaulting to max_results=5")
```

**Why This Helps:**
- Prevents huge responses by default
- User must explicitly request more results with LIMIT
- Reduces token usage and response time
- Safer default behavior

---

## How It Works Now

### Example 1: Query Without LIMIT

**User Query:**
```
"search for emails containing the word attachment"
```

**Generated SQL:**
```sql
SELECT subject, sender FROM gmail_emails
WHERE subject LIKE '%attachment%' OR body LIKE '%attachment%'
-- ❌ No LIMIT clause
```

**Before Fix:**
- Gmail returns ALL matching emails (could be 100+)
- Response: 563KB → Truncated → JSON error → 500 error

**After Fix:**
- System adds `max_results=5` automatically ✅
- Gmail returns only 5 emails
- Response: ~5-10KB → Fast and reliable ✅

**Agent Response:**
```
Here are the 5 most recent emails matching "attachment":

| Subject | Sender |
|---------|--------|
| Invoice Attachment | billing@company.com |
| Please see attachment | john@example.com |
| ...

Note: Only showing 5 results. Add LIMIT to your query to see more.
```

### Example 2: Query With LIMIT

**User Query:**
```
"show me 20 emails about attachments"
```

**Generated SQL:**
```sql
SELECT * FROM gmail_emails
WHERE subject LIKE '%attachment%'
LIMIT 20  -- ✅ Explicit LIMIT
```

**Behavior:**
- System respects the LIMIT 20 ✅
- Gmail returns 20 emails
- Response: ~20-40KB → Handled properly ✅

### Example 3: Response Still Too Large

**User Query:**
```
"show me 100 emails"
```

**Generated SQL:**
```sql
SELECT * FROM gmail_emails LIMIT 100
```

**Behavior:**
- Gmail returns 100 emails
- Response size: 150KB (exceeds 100KB limit)
- System returns error JSON:

```json
{
  "error": "Response too large",
  "message": "Response size: 153420 chars (limit: 100000)",
  "suggestion": "Try reducing max_results parameter or refining your query"
}
```

**Agent Response:**
```
The query returned too much data (153KB). Please try:
1. Reducing the number of results (e.g., LIMIT 50)
2. Adding more specific filters (e.g., date range, specific sender)
3. Requesting fewer columns (e.g., only subject and date)
```

---

## Benefits

### 1. Prevents Huge Responses
- Default 5 results for queries without LIMIT
- Reasonable token usage
- Faster response times

### 2. Better Error Handling
- Valid JSON errors instead of truncated garbage
- Agent can understand and communicate issues
- User gets helpful suggestions

### 3. User Control
- Users can still request more with explicit LIMIT
- System protects against accidental large queries
- Balances usability and safety

### 4. Consistent Behavior
- Works for all virtual tables (Gmail, Slack)
- Works for both AND and OR conditions
- Applies to all query patterns

---

## Testing

### Test Case 1: No LIMIT (Default to 5)

```bash
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "search for emails containing attachment",
    "session_id": "test-session"
  }'
```

**Expected:**
- ✅ Returns 5 emails successfully
- ✅ No truncation warning
- ✅ Fast response (~3-5 seconds)

### Test Case 2: Small LIMIT (Under Threshold)

```bash
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "show me 10 emails about attachments",
    "session_id": "test-session"
  }'
```

**Expected:**
- ✅ Returns 10 emails successfully
- ✅ No truncation
- ✅ Response < 100KB

### Test Case 3: Large LIMIT (Exceeds Threshold)

```bash
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "fetch 100 emails",
    "session_id": "test-session"
  }'
```

**Expected:**
- ⚠️ Response too large error (valid JSON)
- ✅ Agent suggests reducing LIMIT
- ✅ No 500 error, graceful handling

---

## Configuration

### Adjusting Limits

**Response Size Limit:**
```python
# File: tools/compose_io_toolkit.py
MAX_RESPONSE_CHARS = 100000  # ~25K tokens

# To increase (if using larger context models):
MAX_RESPONSE_CHARS = 200000  # ~50K tokens
```

**Default max_results:**
```python
# File: core/virtual_db/executor.py
# Line 278 and 345
params[arg_mapping['limit']] = 5  # Default

# To change default:
params[arg_mapping['limit']] = 10  # More results by default
```

---

## Architecture Diagram

```
User Query: "search for emails about attachments"
    ↓
SQL Agent generates SQL
    ↓
Virtual Query Executor
    ├─ Parse SQL
    ├─ Extract WHERE conditions
    ├─ Extract LIMIT (if present)
    │
    ├─ ❌ BEFORE: if no LIMIT → no max_results
    └─ ✅ AFTER: if no LIMIT → max_results=5 (default)
    ↓
ComposeIO Toolkit → Gmail API
    ├─ Request with max_results=5
    ├─ Gmail returns 5 emails (~5-10KB)
    │
    ├─ ❌ BEFORE: if >100KB → truncate mid-JSON → invalid
    └─ ✅ AFTER: if >100KB → return valid JSON error
    ↓
Response Formatter
    ├─ Parse JSON (✅ valid)
    ├─ Format as SQL table
    └─ Return to agent
    ↓
Agent returns results to user ✅
```

---

## Lessons Learned

### 1. Always Set Defaults
- Never assume users will provide LIMIT
- External APIs can return huge datasets
- Default to safe, small limits

### 2. Graceful Truncation
- Never truncate mid-structure (JSON, XML, etc.)
- Return valid error messages
- Provide actionable guidance

### 3. Token Budget Management
- LLM context windows are limited
- Large responses waste tokens
- Smaller, focused responses are faster and cheaper

### 4. Error Messages Matter
- "Provider returned error" is useless
- "Response too large, try LIMIT 10" is helpful
- Users can self-correct with good error messages

---

## Related Files

- [tools/compose_io_toolkit.py](tools/compose_io_toolkit.py) - Response truncation handling
- [core/virtual_db/executor.py](core/virtual_db/executor.py) - Default LIMIT logic
- [core/virtual_db/formatter.py](core/virtual_db/formatter.py) - JSON parsing
- [RAG_ENABLED_BOTH_SOURCES.md](RAG_ENABLED_BOTH_SOURCES.md) - Knowledge base configuration
- [OPENROUTER_EMBEDDINGS_MIGRATION.md](OPENROUTER_EMBEDDINGS_MIGRATION.md) - Embeddings setup

---

## Future Enhancements

### Potential Improvements

1. **Smart LIMIT Adjustment**
   - Detect query type and adjust default accordingly
   - Broader queries → smaller default (e.g., 3)
   - Specific queries → larger default (e.g., 10)

2. **Response Streaming**
   - Stream results incrementally
   - Show first N results, load more on request
   - Better UX for large result sets

3. **Compression**
   - Compress large responses
   - Reduce token usage
   - Faster transmission

4. **Pagination**
   - Support OFFSET for pagination
   - Allow users to page through results
   - Better than requiring LIMIT adjustments

---

**Last Updated:** 2026-01-28
**Status:** ✅ Fixed and Tested
**Impact:** High - Prevents 500 errors on Gmail queries
