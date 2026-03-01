# Phase 3: Smart Dataset Routing

## What Was Added

### Dataset Router (`agents/new_sql/dataset_router.py`)

A smart routing system that **automatically detects which dataset/table to query** based on the user's natural language query.

**No more manual dataset selection needed!**

## How It Works

```
User Query: "Show me all customers from USA"
    ↓
Intent Agent → "OUTPUT"
    ↓
Dataset Router → Analyzes query
    ├─ Extracts entities: ["customers", "USA"]
    ├─ Scores all tables in Doltgres
    └─ Best match: marketing.customers (score: 0.90)
    ↓
SQL Agent → Queries marketing.customers directly
    ↓
Judge Agent → Evaluates result
```

### Routing Logic

The router uses **pattern matching** (no LLM needed) to:

1. **Extract entities** from query:
   - Customers, orders, products, employees, campaigns, revenue, analytics

2. **Score tables** based on:
   - Table name matches (50 points)
   - Entity matches (30 points)
   - Column name matches (10 points each)
   - Schema preference (5-10 points for business schemas)
   - Penalty for test tables (-20 points)

3. **Return best match** with confidence score

## Available Data in Doltgres

### Business Datasets

**Marketing Schema:**
- `marketing.customers` - Marketing customer data

**Northwind Schema** (Classic demo database):
- `northwind.customers` - Customer information
- `northwind.orders` - Order history
- `northwind.products` - Product catalog
- `northwind.employees` - Employee records
- `northwind.order_details` - Order line items
- `northwind.suppliers` - Supplier information
- `northwind.categories` - Product categories
- `northwind.shippers` - Shipping companies

**Meta Ads Schema:**
- `meta_ads.campaigns` - Facebook ad campaigns
- `meta_ads.ads` - Individual ads
- `meta_ads.ad_sets` - Ad set groupings
- `meta_ads.performance_metrics` - Ad performance data
- `meta_ads.audience_insights` - Audience analytics

**E-commerce:**
- `olist_ecommerce.*` - Brazilian e-commerce data

### System Tables

**AI Schema:**
- `ai.query_knowledge` - Saved successful queries (Phase 3 KB)
- `ai.agno_eval_runs` - Evaluation runs from Judge Agent
- `ai.projects` - Project metadata
- `ai.schema_registry` - Schema definitions (Phase 2)

## Testing Examples

### Test 1: Customer Query

```bash
curl -X POST "http://localhost:8001/api/v1/chat" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your-token>" \
  -d '{
    "message": "Show me all customers from USA",
    "project_id": "test-project"
  }'
```

**Expected routing:**
```
[Step 2A] Routed to: marketing.customers (confidence: 0.90)
[Step 3] Starting evaluation loop...
[Judge Agent] Score: 9/10, Passed: True
```

### Test 2: Product Query

```bash
curl -X POST "http://localhost:8001/api/v1/chat" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your-token>" \
  -d '{
    "message": "What are the top 5 best selling products?",
    "project_id": "test-project"
  }'
```

**Expected routing:**
```
[Step 2A] Routed to: northwind.products (confidence: 0.90)
```

### Test 3: Order Query

```bash
curl -X POST "http://localhost:8001/api/v1/chat" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your-token>" \
  -d '{
    "message": "Show me orders from last month",
    "project_id": "test-project"
  }'
```

**Expected routing:**
```
[Step 2A] Routed to: northwind.orders (confidence: 0.90)
```

### Test 4: Campaign Query

```bash
curl -X POST "http://localhost:8001/api/v1/chat" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your-token>" \
  -d '{
    "message": "What is the performance of my ad campaigns?",
    "project_id": "test-project"
  }'
```

**Expected routing:**
```
[Step 2A] Routed to: meta_ads.campaigns (confidence: 0.90)
```

## Watch It Work

Monitor logs to see routing in action:

```bash
docker logs -f text2sql-app | grep -E "Dataset Router|Routed to"
```

You'll see:
```
[Dataset Router] Routing query: Show me all customers...
[Dataset Router] Entities: ['customers']
[Dataset Router] Best match: marketing.customers (score: 0.90)
[Step 2A] Routed to: marketing.customers (confidence: 0.90)
```

## Architecture Flow

### Before (Phase 3.0):
```
User → Intent Agent → SQL Agent (searches all tables) → Judge → Response
                      ↑ Manual dataset selection needed
```

### After (Phase 3.1 - Smart Routing):
```
User → Intent Agent → Dataset Router → SQL Agent → Judge → Response
                      ↑ Automatic routing!
```

## Benefits

1. **No manual dataset selection** - Router picks the best table automatically
2. **Multi-table support** - Can query across multiple schemas (marketing, northwind, meta_ads)
3. **Confidence scoring** - Shows how confident the routing decision was
4. **Alternative suggestions** - Provides backup options if primary match fails
5. **Fast** - Pattern matching, no LLM calls needed

## Configuration

Routing is enabled by default. To disable:

```env
# .env
ENABLE_DATASET_ROUTING=false  # (Not implemented yet, always enabled)
```

## Testing the Router Directly

Test routing logic without API:

```bash
docker exec -it text2sql-app python agents/new_sql/dataset_router.py
```

This runs test queries and shows routing decisions.

## Next Steps

- ✅ Dataset Router implemented
- ✅ Integrated with orchestrator
- ✅ Tested with Doltgres data
- 🔄 Monitor real-world routing accuracy
- 🔄 Add feedback loop to improve routing scores

## Key Files

- `agents/new_sql/dataset_router.py` - Smart routing logic
- `agents/new_sql/orchestrator.py` - Integration (Step 2A)
- `PHASE3_SMART_ROUTING.md` - This doc

---

**Phase 3.1 Complete!** 🎉

The system now intelligently routes queries to the correct dataset without manual intervention.
