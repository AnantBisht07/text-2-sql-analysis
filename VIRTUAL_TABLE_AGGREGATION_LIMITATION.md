# Virtual Table Aggregation Limitation

## Issue Summary

**Problem:** User queries requiring aggregation (GROUP BY, COUNT, etc.) fail when targeting virtual tables (Gmail, Slack).

**User Query:**
```
"fetch the name of sender in mails which are very common and are sent by the same sender"
```

**Agent Generated SQL:**
```sql
SELECT sender, COUNT(*) as email_count
FROM gmail_emails
GROUP BY sender
ORDER BY email_count DESC
LIMIT 10
```

**Result:** ❌ Failed - Virtual tables don't support aggregation

**Date Fixed:** 2026-01-28

---

## The Problem

### What Happened

1. **User asked for common senders** (requires aggregation/counting)
2. **Agent generated GROUP BY query** with COUNT()
3. **Virtual executor can't parse aggregation** - only supports simple SELECT/WHERE
4. **Mapped to just `{max_results: 10}`** - no grouping/counting
5. **Fetched ALL emails** (563KB response)
6. **Response truncated** → Agent confused → Said "no data"

### Root Cause

Virtual tables are **SQL-like interfaces** to external APIs (Gmail, Slack), not real databases:
- Gmail API returns JSON, not SQL result sets
- No native support for GROUP BY, COUNT, SUM, etc.
- Aggregation would require fetching ALL data and post-processing

---

## Current Limitations

### ❌ Not Supported on Virtual Tables

| Feature | Example | Why Not Supported |
|---------|---------|-------------------|
| **GROUP BY** | `GROUP BY sender` | Would need to fetch all data first |
| **Aggregation Functions** | `COUNT(*)`, `SUM(total)`, `AVG(price)` | Not available in Gmail/Slack APIs |
| **HAVING** | `HAVING COUNT(*) > 5` | Depends on GROUP BY |
| **DISTINCT** | `SELECT DISTINCT sender` | Would need to fetch all unique values |
| **Complex ORDER BY** | `ORDER BY COUNT(*) DESC` | Ordering by aggregated values |

### ✅ Supported on Virtual Tables

| Feature | Example | How It Works |
|---------|---------|--------------|
| **Simple SELECT** | `SELECT sender, subject` | Direct field mapping |
| **WHERE with =** | `WHERE sender = 'bob@example.com'` | Maps to Gmail `from:` parameter |
| **WHERE with LIKE** | `WHERE subject LIKE '%invoice%'` | Maps to Gmail query string |
| **AND conditions** | `WHERE ... AND ...` | Combines multiple Gmail filters |
| **OR conditions** | `WHERE ... OR ...` | Gmail query with OR operators |
| **LIMIT** | `LIMIT 10` | Maps to `max_results` parameter |

---

## The Solution

### Fix Applied

Added **aggregation detection** in [core/virtual_db/executor.py](core/virtual_db/executor.py) (lines 103-120):

```python
# Step 1: Check for unsupported SQL features
query_upper = query.upper()
unsupported_features = []

if 'GROUP BY' in query_upper:
    unsupported_features.append('GROUP BY')
if re.search(r'\b(COUNT|SUM|AVG|MIN|MAX|STDDEV)\s*\(', query_upper):
    unsupported_features.append('aggregation functions (COUNT, SUM, AVG, etc.)')
if 'HAVING' in query_upper:
    unsupported_features.append('HAVING')
if 'DISTINCT' in query_upper:
    unsupported_features.append('DISTINCT')

if unsupported_features:
    features_str = ', '.join(unsupported_features)
    raise UnsupportedQueryError(
        f"Virtual tables do not support {features_str}. "
        f"Please fetch the raw data with a simple SELECT query and process it afterwards."
    )
```

### New Behavior

**When user asks for aggregated data:**

1. Agent generates GROUP BY query
2. **System detects unsupported features** and returns clear error
3. **Agent sees error** and adjusts strategy:
   - Fetches raw data with simple SELECT
   - Processes aggregation in Python/agent logic
   - Returns aggregated results to user

---

## Workarounds

### Method 1: Let the Agent Handle It (Recommended)

**User Query:**
```
"Which senders email me most frequently?"
```

**Agent Strategy:**
1. Tries GROUP BY query
2. Gets "not supported" error
3. **Fetches raw emails:** `SELECT sender FROM gmail_emails LIMIT 100`
4. **Processes in Python:** Counts senders, finds most frequent
5. Returns result to user

**Benefit:** Seamless user experience, agent figures it out

### Method 2: Request Raw Data

**User Query:**
```
"Get me 50 emails with sender names, I'll analyze them myself"
```

**Query:**
```sql
SELECT sender, subject, date FROM gmail_emails LIMIT 50
```

**Result:** Raw data returned, user does analysis

### Method 3: Use E-commerce Tables (Real PostgreSQL)

Aggregations **DO work** on real PostgreSQL tables:

**Query:**
```sql
SELECT customer_id, COUNT(*) as order_count
FROM orders
GROUP BY customer_id
ORDER BY order_count DESC
LIMIT 10
```

**Result:** ✅ Works perfectly (real database)

---

## Example Flows

### Example 1: Common Email Senders

**User:** "Show me which senders email me most frequently"

**Agent Flow:**
```
1. Generate: SELECT sender, COUNT(*) FROM gmail_emails GROUP BY sender...
2. Error: "GROUP BY and aggregation functions not supported"
3. Adjust: SELECT sender FROM gmail_emails LIMIT 100
4. Fetch raw data
5. Process in Python:
   - Count occurrences of each sender
   - Sort by frequency
   - Format as table
6. Return:
   | Sender | Email Count |
   |--------|-------------|
   | bob@example.com | 25 |
   | alice@example.com | 18 |
   | ...
```

### Example 2: Total Revenue (E-commerce)

**User:** "Show me total revenue by customer"

**Agent Flow:**
```
1. Generate: SELECT customer_id, SUM(total) FROM orders GROUP BY customer_id
2. Check: orders is a REAL table (not virtual)
3. Execute: Query runs on PostgreSQL ✅
4. Return:
   | Customer ID | Total Revenue |
   |-------------|---------------|
   | 123 | $5,432.10 |
   | 456 | $3,221.50 |
   | ...
```

---

## Error Messages

### Before Fix

```
Result: No emails found in the virtual table.

The gmail_emails table appears to be empty.
```

**Problem:** Confusing - there ARE emails, but aggregation failed silently

### After Fix

```
Error: Unsupported Query

Virtual tables do not support GROUP BY, aggregation functions (COUNT, SUM, AVG, etc.).

Please fetch the raw data with a simple SELECT query and process it afterwards.

Example:
  Instead of: SELECT sender, COUNT(*) FROM gmail_emails GROUP BY sender
  Use: SELECT sender FROM gmail_emails LIMIT 100

Then analyze the results.
```

**Benefit:** Clear guidance on what to do instead

---

## Technical Details

### Detection Logic

```python
# Detect GROUP BY
if 'GROUP BY' in query.upper():
    # Raise error

# Detect aggregation functions
if re.search(r'\b(COUNT|SUM|AVG|MIN|MAX|STDDEV)\s*\(', query.upper()):
    # Raise error

# Detect HAVING (requires GROUP BY)
if 'HAVING' in query.upper():
    # Raise error

# Detect DISTINCT
if 'DISTINCT' in query.upper():
    # Raise error
```

### Why This Approach

1. **Fail fast** - Detect unsupported features immediately
2. **Clear error messages** - Tell agent exactly what's wrong
3. **Actionable guidance** - Suggest alternative approach
4. **Let agent adapt** - Agent can adjust strategy automatically

---

## Future Enhancements

### Possible Solutions

#### Option 1: Post-Processing Aggregation

```python
# Fetch raw data from virtual table
emails = execute_virtual_query("SELECT sender FROM gmail_emails LIMIT 1000")

# Aggregate in Python
sender_counts = {}
for email in emails:
    sender = email['sender']
    sender_counts[sender] = sender_counts.get(sender, 0) + 1

# Sort and format
sorted_senders = sorted(sender_counts.items(), key=lambda x: x[1], reverse=True)
return format_as_table(sorted_senders[:10])
```

**Pros:**
- Works with existing virtual table infrastructure
- No API changes needed
- Flexible - can support any aggregation logic

**Cons:**
- Must fetch more data than needed
- Performance impact for large datasets
- Token usage increases

#### Option 2: Dedicated Aggregation Tool

```python
# New tool for aggregated queries
def get_common_email_senders(limit=10):
    """Get most frequent email senders"""
    emails = fetch_all_emails()  # Internal fetch
    sender_counts = aggregate_by_sender(emails)
    return sender_counts[:limit]
```

**Pros:**
- Optimized for specific use cases
- Better performance
- Lower token usage

**Cons:**
- Need to create tool for each aggregation type
- More maintenance
- Less flexible

#### Option 3: Let Agent Handle (Current Approach)

**Pros:**
- No code changes needed
- Agent already knows how to aggregate
- Flexible - works for any aggregation

**Cons:**
- May fetch more data than strictly necessary
- Slightly higher latency

**Decision:** Stick with Option 3 (let agent handle) for now

---

## Testing

### Test Case 1: GROUP BY Detection

```bash
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "show me which senders email me most"
  }'
```

**Expected:**
1. Agent generates GROUP BY query
2. System returns "not supported" error
3. Agent fetches raw data instead
4. Agent aggregates in Python
5. Returns formatted result ✅

### Test Case 2: COUNT() Detection

```bash
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "how many emails do I have from each sender"
  }'
```

**Expected:**
- Detects COUNT() aggregation
- Returns clear error message
- Agent adjusts strategy ✅

### Test Case 3: Real Table Aggregation (Should Work)

```bash
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "show me total revenue by customer"
  }'
```

**Expected:**
- Uses real `orders` table
- GROUP BY works perfectly ✅
- Returns aggregated data

---

## Summary

**The Issue:**
- Virtual tables (Gmail, Slack) don't support SQL aggregation (GROUP BY, COUNT, etc.)
- Queries with aggregation failed confusingly

**The Fix:**
- ✅ Detect unsupported features early
- ✅ Return clear, actionable error messages
- ✅ Let agent adapt strategy automatically
- ✅ Agent fetches raw data and aggregates in Python

**User Experience:**
- User asks for aggregated data
- Agent figures out the limitation
- Agent adjusts strategy seamlessly
- User gets the answer they wanted

**No action required from users** - the agent handles it! 🎯

---

## Related Documentation

- [Virtual Table Implementation](COMPLETE_ARCHITECTURE_FLOW.md) - Architecture overview
- [Gmail Large Response Fix](GMAIL_LARGE_RESPONSE_FIX.md) - Default LIMIT protection
- [Virtual DB Schema](core/virtual_db/schema.py) - Virtual table definitions
- [Virtual Executor](core/virtual_db/executor.py) - Query execution logic

---

**Last Updated:** 2026-01-28
**Status:** ✅ Fixed and Documented
**Impact:** Prevents confusing errors on aggregation queries
