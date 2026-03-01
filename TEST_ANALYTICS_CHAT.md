# Testing Analytics with Agno Chat

## ✅ Setup Complete!

Your analytics data is now queryable via the **Agno Chat API** (SQL Agent).

---

## 🎯 How to Query Analytics

### Step 1: Switch to Analytics Dataset

**First, tell the agent to use the analytics dataset:**

```bash
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "anant-test-111",
    "user_id": "695685b7407539b9367af22f",
    "message": "Switch to analytics dataset"
  }'
```

### Step 2: Ask Analytics Questions

**Now you can ask any analytics question in natural language:**

```bash
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "anant-test-111",
    "user_id": "695685b7407539b9367af22f",
    "message": "Show me the last 7 days of daily usage"
  }'
```

---

## 📊 Example Questions You Can Ask

### 1. Daily Usage Trends
```
"What's the daily usage for the last week?"
"Show me daily requests and credits"
"Calculate the 7-day moving average of API requests"
```

### 2. Weekly Patterns
```
"Show weekly usage trends"
"What's the week-over-week growth rate?"
"Which week had the highest usage?"
```

### 3. API Key Analysis
```
"Which API keys are costing the most?"
"Show me the cost distribution across all active API keys"
"Are my API keys load balanced?"
"Which keys have errors?"
```

### 4. User Behavior
```
"Who are my top 5 power users?"
"Compare test users vs genuine users"
"What's the cost per request for each user segment?"
"How many new users joined in January?"
```

### 5. Cost Efficiency
```
"Calculate cost per request for the last 7 days"
"Show me the cost efficiency trend"
"Which user segment is more cost-efficient?"
```

### 6. Anomaly Detection
```
"Find anomalies in my daily usage"
"Which days had unusual activity?"
"Detect usage spikes in the last month"
```

### 7. Growth Metrics
```
"What's my weekly growth rate?"
"Is usage growing or declining?"
"Show month-over-month comparison"
```

---

## 🚀 Quick Test Script

Save this as `test_analytics.sh`:

```bash
#!/bin/bash

API_URL="http://localhost:8001/api/v1/chat"
PROJECT_ID="anant-test-111"
USER_ID="695685b7407539b9367af22f"

# Function to ask a question
ask() {
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "Question: $1"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    curl -s -X POST "$API_URL" \
      -H "Content-Type: application/json" \
      -d "{
        \"project_id\": \"$PROJECT_ID\",
        \"user_id\": \"$USER_ID\",
        \"message\": \"$1\"
      }" | jq -r '.response'

    echo ""
    echo ""
}

# Switch to analytics dataset
ask "Switch to analytics dataset"

# Run analytics queries
ask "Show me the last 7 days of daily usage"
ask "Which API keys cost the most?"
ask "Who are my top 5 power users?"
ask "Compare test vs genuine users efficiency"
```

Run it:
```bash
chmod +x test_analytics.sh
./test_analytics.sh
```

---

## 📋 Available Datasets

The SQL Agent now knows about these datasets:

1. **analytics** - Your API usage analytics (NEW!)
2. **olist** - E-commerce data (default)
3. **northwind** - Trading company data
4. **circle_lms** - Learning management system
5. **meta_ads** - Facebook/Instagram ads
6. **bird_california_schools** - Education data

To switch datasets:
```
"Switch to analytics dataset"
"Use the analytics dataset"
"Change to olist dataset"
```

---

## 🎨 What the SQL Agent Will Do

When you ask an analytics question:

1. **Understand** your natural language question
2. **Generate** complex SQL query against `analytics.*` tables
3. **Execute** the query in PostgreSQL
4. **Format** results as tables/insights
5. **Return** analysis with potential chart specs

### Example Flow:

**You ask:**
> "What's the 7-day moving average of requests?"

**SQL Agent generates:**
```sql
SELECT
    date,
    total_requests,
    AVG(total_requests) OVER (
        ORDER BY date
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ) as ma_7d
FROM analytics.daily_usage
ORDER BY date DESC
LIMIT 30;
```

**You get back:**
- Formatted table with results
- Natural language insights
- Chart specification (if enabled)

---

## 🔍 Verify Analytics Tables Are Accessible

Test if the agent can see analytics tables:

```bash
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "anant-test-111",
    "user_id": "695685b7407539b9367af22f",
    "message": "List all tables in the analytics schema"
  }'
```

Expected tables:
- analytics.daily_usage
- analytics.api_keys
- analytics.top_users
- analytics.user_breakdown
- analytics.weekly_aggregates

---

## 📊 Sample Response

**Question:** "Show me the last 5 days of usage"

**Expected Response:**
```
Based on your analytics data, here are the last 5 days of API usage:

| Date       | Requests | Credits  |
|------------|----------|----------|
| 2026-01-31 | 376      | $1,068.78|
| 2026-01-30 | 151      | $1,234.06|
| 2026-01-29 | 155      | $495.43  |
| 2026-01-28 | 143      | $445.88  |
| 2026-01-27 | 69       | $96.12   |

**Key Insights:**
- Peak day: Jan 31 (376 requests)
- Average: 178.8 requests/day
- Total credits: $3,340.27

**SQL Query Executed:**
```sql
SELECT date, total_requests, total_credits
FROM analytics.daily_usage
ORDER BY date DESC
LIMIT 5;
```
```

---

## ⚙️ Troubleshooting

### Issue: "Table analytics.daily_usage does not exist"

**Fix:** The agent might not have switched to the analytics dataset.

Try:
```
"Switch to analytics dataset"
"Use the analytics schema"
```

### Issue: "No data returned"

**Check:** Verify data exists:
```bash
docker exec text2sql-app bash -c "PGPASSWORD=ai psql -h pgvector-1 -U ai -d ai -c 'SELECT COUNT(*) FROM analytics.daily_usage;'"
```

Should show: 32 rows

### Issue: Agent doesn't understand analytics questions

**Solution:** Be more explicit:
- ❌ "Show usage"
- ✅ "Show me daily usage from analytics.daily_usage table"

---

## 🎯 Next Steps

Now that analytics is working with chat:

1. **Test** different analytics questions
2. **Save** useful queries to knowledge base
3. **Create** dashboards or reports
4. **Automate** data refresh (weekly)
5. **Add** forecasting and predictions

---

**Status:** ✅ Analytics accessible via Agno Chat
**Endpoint:** `http://localhost:8001/api/v1/chat`
**Dataset:** `analytics`
**Tables:** 5 (daily_usage, api_keys, top_users, user_breakdown, weekly_aggregates)
**Data Range:** 2025-12-31 to 2026-01-31 (32 days)
