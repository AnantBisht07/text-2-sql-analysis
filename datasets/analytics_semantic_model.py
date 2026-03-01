"""
OpenAnalyst API Analytics Semantic Model
==========================================

This semantic model defines the structure and relationships of the analytics
schema for API usage tracking, cost analysis, and user behavior.

Tables:
- analytics.daily_usage: Daily request and credit aggregates
- analytics.api_keys: API key performance tracking
- analytics.top_users: Power user identification
- analytics.user_breakdown: User segmentation (test vs genuine)
- analytics.weekly_aggregates: Pre-computed weekly statistics (materialized view)

Usage:
    from datasets.analytics_semantic_model import ANALYTICS_SEMANTIC_MODEL
"""

ANALYTICS_SEMANTIC_MODEL = """
# OpenAnalyst API Analytics Semantic Model

## Schema: analytics

The analytics schema contains tables for tracking API key usage, user behavior, and cost metrics.

---

## Table: analytics.daily_usage

**Purpose:** Track daily aggregated usage statistics for requests and credits.

**Columns:**
- `id` (SERIAL PRIMARY KEY): Auto-increment ID
- `date` (DATE NOT NULL UNIQUE): The calendar date for this usage record
- `total_requests` (INTEGER NOT NULL): Total API requests for this day
- `total_credits` (DECIMAL(10,2) NOT NULL): Total credits consumed for this day
- `created_at` (TIMESTAMP): Record creation timestamp
- `updated_at` (TIMESTAMP): Last update timestamp

**Use Cases:**
- Daily usage trends: `SELECT date, total_requests, total_credits FROM analytics.daily_usage ORDER BY date DESC`
- Moving averages: Calculate 7-day/30-day moving averages
- Growth rate analysis: Compare week-over-week or month-over-month
- Anomaly detection: Identify unusual spikes or drops in usage

**Example Queries:**
```sql
-- Last 7 days of usage
SELECT date, total_requests, total_credits
FROM analytics.daily_usage
WHERE date >= CURRENT_DATE - INTERVAL '7 days'
ORDER BY date DESC;

-- 7-day moving average
SELECT
    date,
    total_requests,
    AVG(total_requests) OVER (ORDER BY date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) as avg_requests_7d
FROM analytics.daily_usage
ORDER BY date DESC;
```

---

## Table: analytics.api_keys

**Purpose:** Track individual API key performance and costs.

**Columns:**
- `id` (SERIAL PRIMARY KEY): Auto-increment ID
- `key_number` (INTEGER NOT NULL): Key sequence number
- `key_name` (VARCHAR(255) NOT NULL): Human-readable key name (e.g., "Openanalyst-max-b.1")
- `key_prefix` (VARCHAR(50) NOT NULL): Partial key for identification (e.g., "sk-or-v1-7e1c95...")
- `status` (VARCHAR(50) NOT NULL): Key status (Active, Error, Disabled)
- `usage_dollars` (DECIMAL(10,4)): Total dollars spent on this key
- `limit_dollars` (VARCHAR(50)): Spending limit (if any)
- `balance_dollars` (VARCHAR(50)): Remaining balance (if applicable)
- `is_free_tier` (VARCHAR(10)): Whether key is on free tier
- `rate_limit` (VARCHAR(50)): Rate limiting configuration
- `snapshot_date` (DATE NOT NULL): Date of this snapshot
- `created_at` (TIMESTAMP): Record creation timestamp
- `updated_at` (TIMESTAMP): Last update timestamp

**Use Cases:**
- Key load balancing: Identify overused vs underused keys
- Cost distribution: See which keys consume most credits
- Status monitoring: Track active vs error keys
- Cost efficiency: Calculate cost per key relative to usage

**Example Queries:**
```sql
-- Active keys with their costs
SELECT key_name, usage_dollars, status
FROM analytics.api_keys
WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM analytics.api_keys)
  AND status = 'Active'
ORDER BY usage_dollars DESC;

-- Cost distribution across keys
SELECT
    key_name,
    usage_dollars,
    ROUND(usage_dollars * 100.0 / SUM(usage_dollars) OVER (), 2) as pct_of_total
FROM analytics.api_keys
WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM analytics.api_keys)
  AND status = 'Active';
```

---

## Table: analytics.top_users

**Purpose:** Identify and track power users (highest usage).

**Columns:**
- `id` (SERIAL PRIMARY KEY): Auto-increment ID
- `email` (VARCHAR(255) NOT NULL): User email address
- `total_requests` (INTEGER NOT NULL): Total requests made by this user
- `total_credits` (DECIMAL(10,2) NOT NULL): Total credits consumed by this user
- `snapshot_date` (DATE NOT NULL): Date of this snapshot
- `rank` (INTEGER): User's rank by usage (1 = highest)
- `created_at` (TIMESTAMP): Record creation timestamp
- `updated_at` (TIMESTAMP): Last update timestamp

**Use Cases:**
- Power user identification: Find top 5, 10, or 20 users
- User engagement: Track how concentrated usage is among top users
- Cost attribution: Understand which users drive most costs
- Retention analysis: Monitor if top users remain active

**Example Queries:**
```sql
-- Top 5 users by requests
SELECT email, total_requests, total_credits, rank
FROM analytics.top_users
WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM analytics.top_users)
ORDER BY rank
LIMIT 5;

-- Calculate what % of usage comes from top 5 users
WITH totals AS (
    SELECT SUM(total_requests) as all_requests FROM analytics.user_breakdown
    WHERE metric = 'Requests' AND snapshot_date = (SELECT MAX(snapshot_date) FROM analytics.user_breakdown)
),
top_5 AS (
    SELECT SUM(total_requests) as top_requests FROM analytics.top_users
    WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM analytics.top_users) AND rank <= 5
)
SELECT
    top_requests,
    all_requests,
    ROUND(top_requests * 100.0 / all_requests, 2) as pct_of_total
FROM top_5, totals;
```

---

## Table: analytics.user_breakdown

**Purpose:** User segmentation analysis (test vs genuine users).

**Columns:**
- `id` (SERIAL PRIMARY KEY): Auto-increment ID
- `metric` (VARCHAR(100) NOT NULL): Metric name (e.g., "Total Users", "Requests", "Credits Used")
- `total` (INTEGER): Total value across all users
- `test_users` (INTEGER): Value for test users
- `genuine_users` (INTEGER): Value for genuine (real) users
- `snapshot_date` (DATE NOT NULL): Date of this snapshot
- `created_at` (TIMESTAMP): Record creation timestamp
- `updated_at` (TIMESTAMP): Last update timestamp

**Use Cases:**
- User segmentation: Understand test vs genuine user behavior
- ROI analysis: Calculate revenue per genuine user
- Cost efficiency: Compare cost per request for test vs genuine
- Growth tracking: Monitor genuine user acquisition over time

**Example Queries:**
```sql
-- User segmentation overview
SELECT metric, total, test_users, genuine_users
FROM analytics.user_breakdown
WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM analytics.user_breakdown)
ORDER BY metric;

-- Cost efficiency: Credits per request for each segment
SELECT
    (SELECT genuine_users FROM analytics.user_breakdown WHERE metric = 'Credits Used' AND snapshot_date = s.snapshot_date) * 1.0 /
    (SELECT genuine_users FROM analytics.user_breakdown WHERE metric = 'Requests' AND snapshot_date = s.snapshot_date) as genuine_cost_per_request,
    (SELECT test_users FROM analytics.user_breakdown WHERE metric = 'Credits Used' AND snapshot_date = s.snapshot_date) * 1.0 /
    (SELECT test_users FROM analytics.user_breakdown WHERE metric = 'Requests' AND snapshot_date = s.snapshot_date) as test_cost_per_request
FROM analytics.user_breakdown s
WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM analytics.user_breakdown)
LIMIT 1;
```

---

## Materialized View: analytics.weekly_aggregates

**Purpose:** Pre-computed weekly statistics for faster queries.

**Columns:**
- `week_start` (TIMESTAMP): Start of the week (Monday)
- `days_in_week` (BIGINT): Number of days with data in this week
- `weekly_requests` (BIGINT): Total requests for the week
- `weekly_credits` (NUMERIC): Total credits for the week
- `avg_daily_requests` (NUMERIC): Average requests per day
- `avg_daily_credits` (NUMERIC): Average credits per day
- `peak_daily_requests` (INTEGER): Highest single day requests
- `min_daily_requests` (INTEGER): Lowest single day requests
- `stddev_requests` (DOUBLE PRECISION): Standard deviation of requests

**Use Cases:**
- Weekly trend analysis: See usage patterns by week
- Consistency monitoring: Track variability (stddev) in usage
- Capacity planning: Identify peak weeks for scaling
- Growth metrics: Calculate week-over-week growth rates

**Refresh:** Run `SELECT analytics.refresh_weekly_aggregates();` after loading new daily data.

**Example Queries:**
```sql
-- Last 8 weeks of usage
SELECT week_start, weekly_requests, weekly_credits, avg_daily_requests
FROM analytics.weekly_aggregates
ORDER BY week_start DESC
LIMIT 8;

-- Week-over-week growth rate
SELECT
    week_start,
    weekly_requests,
    LAG(weekly_requests) OVER (ORDER BY week_start) as prev_week_requests,
    ROUND(
        (weekly_requests - LAG(weekly_requests) OVER (ORDER BY week_start)) * 100.0 /
        LAG(weekly_requests) OVER (ORDER BY week_start),
        2
    ) as growth_rate_pct
FROM analytics.weekly_aggregates
ORDER BY week_start DESC;
```

---

## Helpful Functions

### analytics.cost_efficiency(p_credits DECIMAL, p_requests INTEGER)

Calculate cost per request.

**Returns:** Decimal (credits per request)

**Example:**
```sql
SELECT
    date,
    total_requests,
    total_credits,
    analytics.cost_efficiency(total_credits, total_requests) as cost_per_request
FROM analytics.daily_usage
ORDER BY date DESC
LIMIT 7;
```

---

## Common Analytics Patterns

### 1. Daily Trends with Moving Average
```sql
SELECT
    date,
    total_requests,
    AVG(total_requests) OVER (ORDER BY date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) as ma_7d,
    AVG(total_requests) OVER (ORDER BY date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW) as ma_30d
FROM analytics.daily_usage
WHERE date >= CURRENT_DATE - INTERVAL '60 days'
ORDER BY date;
```

### 2. Anomaly Detection (Z-Score)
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

### 3. User Segmentation ROI
```sql
SELECT
    'Genuine Users' as segment,
    genuine_users as count,
    (SELECT genuine_users FROM analytics.user_breakdown WHERE metric = 'Requests') as requests,
    (SELECT genuine_users FROM analytics.user_breakdown WHERE metric = 'Credits Used') as credits,
    ROUND((SELECT genuine_users FROM analytics.user_breakdown WHERE metric = 'Credits Used') * 1.0 /
          genuine_users, 2) as credits_per_user
FROM analytics.user_breakdown
WHERE metric = 'Total Users'
UNION ALL
SELECT
    'Test Users' as segment,
    test_users,
    (SELECT test_users FROM analytics.user_breakdown WHERE metric = 'Requests'),
    (SELECT test_users FROM analytics.user_breakdown WHERE metric = 'Credits Used'),
    ROUND((SELECT test_users FROM analytics.user_breakdown WHERE metric = 'Credits Used') * 1.0 /
          test_users, 2)
FROM analytics.user_breakdown
WHERE metric = 'Total Users';
```

### 4. Cost Efficiency Trend
```sql
SELECT
    date,
    analytics.cost_efficiency(total_credits, total_requests) as cost_per_request,
    AVG(analytics.cost_efficiency(total_credits, total_requests)) OVER (
        ORDER BY date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ) as ma_7d_efficiency
FROM analytics.daily_usage
WHERE total_requests > 0
ORDER BY date DESC;
```

---

## Relationships

- `analytics.daily_usage` ← Aggregates data from all users and keys
- `analytics.api_keys` → Costs feed into overall budget tracking
- `analytics.top_users` → Subset of users from `user_breakdown.total_users`
- `analytics.user_breakdown` ← Derived from all user activity

---

## Data Refresh Strategy

1. **Daily:** Load new `daily_usage` records
2. **Weekly:** Update `api_keys` snapshot
3. **Weekly:** Refresh `top_users` rankings
4. **Weekly:** Update `user_breakdown` segmentation
5. **After load:** Run `SELECT analytics.refresh_weekly_aggregates();`

"""
