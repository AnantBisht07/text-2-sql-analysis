# Phase 3 Fixes - Smart Routing & Rich Intent

## Issues Identified

### Issue 1: Router Not Working ❌
- Router was added but **never called**
- Environment variables not passed to container
- System was using **OLD SQL agent** (not Phase 3)
- Still searching for test tables instead of using router

**Root Cause:** Container created without environment variables from `.env` file

### Issue 2: Intent Too Simple ❌
**User's Insight:** "Why is intent just OUTPUT? Shouldn't it say 'user wants USA customers'?"

**Before:**
```json
{
  "type": "OUTPUT",
  "confidence": 0.95
}
```

**Problem:** No context about:
- What table user wants
- What filters they're applying
- What action they're performing

## What Was Fixed

### Fix 1: Container Recreation ✅
Recreated `text2sql-app` container with proper environment variables:

```bash
docker stop text2sql-app && docker rm text2sql-app
docker-compose -f docker-compose.yml up -d text2sql-app
```

**Now enabled:**
- ✅ `ENABLE_NEW_SQL_AGENT=true`
- ✅ `JUDGE_AGENT_MODEL=openai/gpt-4o-mini`
- ✅ `INTENT_AGENT_MODEL=deepseek/deepseek-chat`
- ✅ `ENABLE_RAG_ENHANCEMENT=true`
- ✅ `MAX_EVALUATION_RETRIES=3`

### Fix 2: Rich Intent Classification ✅

**Enhanced Intent Agent to return:**

```json
{
  "type": "OUTPUT",
  "action": "filter",
  "entities": {
    "table": "customers",
    "filters": ["country=USA"],
    "fields": ["all"],
    "timeframe": null
  },
  "confidence": 0.95,
  "description": "Filter customers by USA location"
}
```

**Now extracts:**
- **Action**: filter, aggregate, list, analyze, compare, sort
- **Table**: customers, orders, products, etc.
- **Filters**: country=USA, status=active, etc.
- **Fields**: all, specific columns
- **Aggregation**: count, sum, average
- **Timeframe**: last month, 2024, etc.
- **Description**: Human-readable intent

## New Flow

### Before (Broken):
```
User: "Show customers from USA"
  ↓
Intent: "OUTPUT"
  ↓
OLD SQL Agent → Searches all tables → Finds test_customers_*
```

### After (Fixed):
```
User: "Show customers from USA"
  ↓
Intent Agent: {
  "type": "OUTPUT",
  "action": "filter",
  "entities": {"table": "customers", "filters": ["country=USA"]},
  "description": "Filter customers by USA location"
}
  ↓
Dataset Router: → marketing.customers (confidence: 0.90)
  ↓
SQL Agent: → Query marketing.customers WHERE country='USA'
  ↓
Judge Agent: → Score 9/10 ✅
  ↓
Save to KB
```

## Intent Examples

### Example 1: Simple Filter
**Query:** "Show me all customers from USA"

**Intent:**
```json
{
  "type": "OUTPUT",
  "action": "filter",
  "entities": {
    "table": "customers",
    "filters": ["country=USA"],
    "fields": ["all"]
  },
  "confidence": 0.95,
  "description": "Filter customers by USA location"
}
```

### Example 2: Aggregation
**Query:** "What's the total revenue for Q1 2024?"

**Intent:**
```json
{
  "type": "OUTPUT",
  "action": "aggregate",
  "entities": {
    "table": "orders",
    "aggregation": "sum_revenue",
    "timeframe": "Q1 2024"
  },
  "confidence": 0.92,
  "description": "Sum revenue for Q1 2024 timeframe"
}
```

### Example 3: Top N
**Query:** "Show me top 10 best selling products"

**Intent:**
```json
{
  "type": "OUTPUT",
  "action": "sort",
  "entities": {
    "table": "products",
    "filters": ["top_10"],
    "fields": ["name", "sales"],
    "aggregation": "sum_sales"
  },
  "confidence": 0.90,
  "description": "Get top 10 products by sales volume"
}
```

### Example 4: Data Upload
**Query:** "Upload customer data CSV"

**Intent:**
```json
{
  "type": "INJECTION",
  "action": "upload",
  "entities": {"table": "customers"},
  "confidence": 0.95,
  "description": "Upload customer data file"
}
```

## Benefits of Rich Intent

1. **Better Routing**: Router can use extracted entities
2. **Context for SQL Agent**: Agent knows what table/filters are expected
3. **Better Evaluation**: Judge can verify intent matches result
4. **Query Refinement**: Can fix mismatched intent vs SQL
5. **User Feedback**: Can show what system understood

## Testing

### Test 1: Customer Query
```bash
curl -X POST "http://localhost:8001/api/v1/chat" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{
    "message": "Show me all customers from USA",
    "project_id": "test-project"
  }'
```

**Watch logs:**
```bash
docker logs -f text2sql-app | grep -E "Intent|Dataset Router|Routed to"
```

**Expected:**
```
[Intent Agent] type=OUTPUT, action=filter, table=customers, filters=[country=USA]
[Dataset Router] Best match: marketing.customers (score: 0.90)
[Step 2A] Routed to: marketing.customers
```

### Test 2: Aggregation Query
```bash
curl -X POST "http://localhost:8001/api/v1/chat" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{
    "message": "How many orders were placed last month?",
    "project_id": "test-project"
  }'
```

**Expected intent:**
```json
{
  "type": "OUTPUT",
  "action": "aggregate",
  "entities": {
    "table": "orders",
    "aggregation": "count",
    "timeframe": "last month"
  }
}
```

## Key Files Modified

- `agents/new_sql/intent_agent.py` - Enhanced with rich intent extraction
- `agents/new_sql/dataset_router.py` - Smart table routing
- `agents/new_sql/orchestrator.py` - Integrated router (Step 2A)
- `docker-compose.yml` - Added Phase 3 environment variables

## Summary

**Before:** Simple binary classification + manual dataset selection
**After:** Rich intent understanding + automatic smart routing

The system now understands:
- **What** the user wants (action)
- **Where** to look (table)
- **How** to filter (conditions)
- **When** to query (timeframe)

This makes the entire pipeline smarter and more accurate!

---

✅ **Both issues fixed!**
