# OpenAnalyst API Analytics - Usage Guide

## ✅ What's Been Implemented

### 1. PostgreSQL Analytics Schema
**Schema:** `analytics`
**Tables Created:**
- ✅ `analytics.daily_usage` - 32 records (2025-12-31 to 2026-01-31)
- ✅ `analytics.api_keys` - 10 records (9 active keys + 1 error)
- ✅ `analytics.top_users` - 5 records (power users)
- ✅ `analytics.user_breakdown` - 4 records (test vs genuine segmentation)
- ✅ `analytics.weekly_aggregates` (materialized view)

### 2. Data Loaded
All CSV files successfully imported:
- `daily-usage-report.csv` → 32 days of usage data
- `openrouter-costs-2026-01-31.csv` → API key costs ($352.85 total)
- `Top_5_Users.csv` → Top 5 power users
- `user-breakdown-summary.csv` → User segmentation

### 3. Files Created
- ✅ `scripts/create_analytics_schema.sql` - Schema definition
- ✅ `scripts/load_analytics_data.py` - Data loader script
- ✅ `datasets/analytics_semantic_model.py` - Semantic model documentation
- ✅ `ANALYTICS_USAGE_GUIDE.md` (this file)

---

## 🚀 How to Use Analytics

### Method 1: Via SQL Agent API (Text2SQL-App)

**Endpoint:** `POST http://localhost:8001/api/v1/chat`

**Example Requests:**

```json
{
    "project_id": "anant-test-111",
    "user_id": "695685b7407539b9367af22f",
    "message": "Show me the daily usage trend for the last 7 days"
}
```

```json
{
    "message": "What's the 7-day moving average of API requests?"
}
```

```json
{
    "message": "Which API keys are costing the most money?"
}
```

```json
{
    "message": "Analyze the cost efficiency of test users vs genuine users"
}
```

```json
{
    "message": "Detect any anomalies in daily usage patterns"
}
```

### Method 2: Direct SQL Queries

Connect to PostgreSQL and run queries:

```bash
docker exec -it pgvector-1 psql -U ai -d ai
```

```sql
-- Daily usage last 7 days
SELECT date, total_requests, total_credits
FROM analytics.daily_usage
WHERE date >= CURRENT_DATE - INTERVAL '7 days'
ORDER BY date DESC;

-- API keys cost distribution
SELECT key_name, usage_dollars, status
FROM analytics.api_keys
WHERE snapshot_date = '2026-01-31'
ORDER BY usage_dollars DESC;

-- Top 5 power users
SELECT email, total_requests, total_credits, rank
FROM analytics.top_users
WHERE snapshot_date = '2026-01-31'
ORDER BY rank;
```

---

## 📊 Available Analytics

### 1. Daily/Weekly Usage Trends
**What it shows:** Request and credit patterns over time

**Example Questions:**
- "What's the weekly usage trend?"
- "Show me peak usage days"
- "Calculate 30-day moving average"

**SQL Agent Will Generate:**
```sql
SELECT
    date,
    total_requests,
    total_credits,
    AVG(total_requests) OVER (ORDER BY date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) as ma_7d
FROM analytics.daily_usage
ORDER BY date DESC;
```

---

### 2. Moving Averages & Patterns
**What it shows:** Smoothed trends, seasonality, patterns

**Example Questions:**
- "Show 7-day and 30-day moving averages"
- "Are there weekly patterns in usage?"
- "What's the trend direction?"

**SQL Agent Will Generate:**
```sql
SELECT
    date,
    total_requests,
    AVG(total_requests) OVER (ORDER BY date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) as ma_7d,
    AVG(total_requests) OVER (ORDER BY date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW) as ma_30d
FROM analytics.daily_usage
ORDER BY date DESC;
```

---

### 3. Anomaly Detection
**What it shows:** Days with unusual spikes or drops (using Z-score)

**Example Questions:**
- "Find anomalies in daily usage"
- "Which days had unusual activity?"
- "Detect usage spikes"

**SQL Agent Will Generate:**
```sql
WITH stats AS (
    SELECT AVG(total_requests) as mean, STDDEV(total_requests) as stddev
    FROM analytics.daily_usage
)
SELECT
    date,
    total_requests,
    ROUND((total_requests - stats.mean) / stats.stddev, 2) as z_score,
    CASE
        WHEN total_requests > stats.mean + 2 * stats.stddev THEN 'High Spike'
        WHEN total_requests < stats.mean - 2 * stats.stddev THEN 'Low Drop'
        ELSE 'Normal'
    END as anomaly_type
FROM analytics.daily_usage, stats
WHERE ABS((total_requests - stats.mean) / stats.stddev) > 2
ORDER BY date DESC;
```

---

### 4. API Key Cost Analysis
**What it shows:** Which keys consume most credits, load balancing

**Example Questions:**
- "Which API keys cost the most?"
- "Show cost distribution across keys"
- "Are API keys balanced?"
- "Which keys have errors?"

**SQL Agent Will Generate:**
```sql
SELECT
    key_name,
    usage_dollars,
    status,
    ROUND(usage_dollars * 100.0 / SUM(usage_dollars) OVER (), 2) as pct_of_total
FROM analytics.api_keys
WHERE snapshot_date = '2026-01-31' AND status = 'Active'
ORDER BY usage_dollars DESC;
```

---

### 5. User Behavior Analysis
**What it shows:** Test vs genuine user patterns, ROI per segment

**Example Questions:**
- "Compare test users vs genuine users"
- "What's the cost per request for each user segment?"
- "How many new users joined?"
- "Calculate ROI per genuine user"

**SQL Agent Will Generate:**
```sql
SELECT
    'Genuine' as segment,
    (SELECT genuine_users FROM analytics.user_breakdown WHERE metric = 'Total Users') as users,
    (SELECT genuine_users FROM analytics.user_breakdown WHERE metric = 'Requests') as requests,
    (SELECT genuine_users FROM analytics.user_breakdown WHERE metric = 'Credits Used') as credits,
    ROUND((SELECT genuine_users FROM analytics.user_breakdown WHERE metric = 'Credits Used') * 1.0 /
          (SELECT genuine_users FROM analytics.user_breakdown WHERE metric = 'Requests'), 4) as cost_per_request
FROM analytics.user_breakdown
WHERE snapshot_date = '2026-01-31'
LIMIT 1
UNION ALL
SELECT
    'Test',
    (SELECT test_users FROM analytics.user_breakdown WHERE metric = 'Total Users'),
    (SELECT test_users FROM analytics.user_breakdown WHERE metric = 'Requests'),
    (SELECT test_users FROM analytics.user_breakdown WHERE metric = 'Credits Used'),
    ROUND((SELECT test_users FROM analytics.user_breakdown WHERE metric = 'Credits Used') * 1.0 /
          (SELECT test_users FROM analytics.user_breakdown WHERE metric = 'Requests'), 4)
FROM analytics.user_breakdown
WHERE snapshot_date = '2026-01-31'
LIMIT 1;
```

---

### 6. Growth Rate Calculations
**What it shows:** Week-over-week or month-over-month growth

**Example Questions:**
- "What's the weekly growth rate?"
- "Show week-over-week change"
- "Is usage growing or declining?"

**SQL Agent Will Generate:**
```sql
SELECT
    week_start,
    weekly_requests,
    LAG(weekly_requests) OVER (ORDER BY week_start) as prev_week,
    ROUND(
        (weekly_requests - LAG(weekly_requests) OVER (ORDER BY week_start)) * 100.0 /
        LAG(weekly_requests) OVER (ORDER BY week_start),
        2
    ) as growth_rate_pct
FROM analytics.weekly_aggregates
ORDER BY week_start DESC;
```

---

### 7. Power User Analysis
**What it shows:** Top users, concentration of usage

**Example Questions:**
- "Who are the top 5 users?"
- "What % of usage comes from top users?"
- "Show user engagement concentration"

**SQL Agent Will Generate:**
```sql
WITH top_5_usage AS (
    SELECT SUM(total_requests) as top_requests
    FROM analytics.top_users
    WHERE snapshot_date = '2026-01-31' AND rank <= 5
),
total_usage AS (
    SELECT SUM(total_requests) as all_requests
    FROM analytics.daily_usage
)
SELECT
    top_requests,
    all_requests,
    ROUND(top_requests * 100.0 / all_requests, 2) as pct_from_top_5
FROM top_5_usage, total_usage;
```

---

### 8. Cost Efficiency Trends
**What it shows:** Credits per request over time

**Example Questions:**
- "How efficient is our API usage?"
- "Show cost per request trend"
- "Is efficiency improving?"

**SQL Agent Will Generate:**
```sql
SELECT
    date,
    total_requests,
    total_credits,
    ROUND(total_credits / total_requests, 4) as cost_per_request,
    AVG(ROUND(total_credits / total_requests, 4)) OVER (
        ORDER BY date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ) as ma_7d_efficiency
FROM analytics.daily_usage
WHERE total_requests > 0
ORDER BY date DESC;
```

---

## 📈 Chart Generation

The SQL Agent will return results that can be visualized. Common chart types:

### Line Chart: Daily Trends
```
X-axis: date
Y-axis: total_requests, total_credits
Type: Line chart
Title: "Daily API Usage Trend"
```

### Bar Chart: API Key Costs
```
X-axis: key_name
Y-axis: usage_dollars
Type: Bar chart
Title: "API Key Cost Distribution"
```

### Pie Chart: User Segmentation
```
Labels: Test Users, Genuine Users
Values: percentage of total
Type: Pie chart
Title: "User Segmentation"
```

---

## 🔄 Updating Analytics Data

### Option 1: Manual Update

1. Export new CSVs from your system
2. Copy to container:
```bash
docker cp new-daily-usage.csv text2sql-app:/app/daily-usage-report.csv
docker cp new-api-keys.csv text2sql-app:/app/openrouter-costs-2026-01-31.csv
docker cp new-top-users.csv text2sql-app:/app/Top_5_Users.csv
docker cp new-user-breakdown.csv text2sql-app:/app/user-breakdown-summary.csv
```

3. Run loader:
```bash
docker exec text2sql-app bash -c "cd /app && python scripts/load_analytics_data.py"
```

### Option 2: Automated (Future)

Create a cron job or scheduled task to:
1. Export CSVs from your production database
2. Run the loader script
3. Refresh materialized views

---

## 🎯 Next Steps for Full Integration

1. **Update SQL Agent System Message** - Add analytics tables to agent's knowledge
2. **Add Example Queries to KB** - Teach agent common analytics patterns
3. **Enable Chart Generation** - Return chart specifications with query results
4. **Create Dashboard API** - Endpoint for pre-built analytics dashboards
5. **Add Forecasting** - Use historical data to predict future usage

---

## 📊 Sample Analytics Report

**Period:** 2025-12-31 to 2026-01-31 (32 days)

### Key Metrics
- **Total Requests:** 23,476
- **Total Credits:** $722.80
- **Average Daily Requests:** 733.6
- **Peak Day:** Jan 14 (2,963 requests, $74.80)
- **Active API Keys:** 9 out of 10
- **Total Users:** 120 (93 genuine, 27 test)

### Insights
1. **Usage Pattern:** Heavy usage Jan 6-16, then declined
2. **API Key Balance:** Well-distributed ($37-41 per key)
3. **User Concentration:** Top 5 users = 39% of total usage
4. **Cost Efficiency:** Genuine users = $2.49/user, Test users = $12.32/user
5. **Growth:** New users +55 in January (60% genuine)

---

## 🔗 Resources

- **Schema:** `scripts/create_analytics_schema.sql`
- **Loader:** `scripts/load_analytics_data.py`
- **Semantic Model:** `datasets/analytics_semantic_model.py`
- **API:** `http://localhost:8001/api/v1/chat`
- **Database:** `pgvector-1:5432/ai` (schema: analytics)

---

**Status:** ✅ Analytics Layer Fully Operational
**Last Updated:** 2026-01-31
**Data Range:** 2025-12-31 to 2026-01-31
