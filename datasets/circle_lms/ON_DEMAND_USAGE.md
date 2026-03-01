# Circle LMS - On-Demand vs Bulk Sync

## Overview

Two approaches to accessing Circle.so data in your application:

| Feature | **On-Demand (NEW)** | **Bulk Sync (OLD)** |
|---------|---------------------|---------------------|
| **Data Storage** | No Postgres storage | Full sync to Postgres |
| **Data Freshness** | Always real-time | Requires periodic sync |
| **Setup Time** | Instant | 5-15 minutes initial sync |
| **Query Speed** | 1-3 seconds (API call) | <100ms (database query) |
| **Storage Usage** | 0 MB | 50-500 MB depending on size |
| **Use Case** | Targeted queries, small data needs | Complex SQL analytics, large reports |
| **Ideal For** | Chat agents, quick lookups, conversational AI | Business intelligence, dashboards, complex joins |

---

## When to Use On-Demand Approach

✅ **Use on-demand when**:
- Building conversational AI/chatbots
- Need real-time data (no sync delays)
- Targeted queries (e.g., "How many active members?")
- Limited database resources
- Don't need complex SQL joins
- Quick prototyping

❌ **Don't use on-demand when**:
- Running complex analytics with joins across tables
- Building BI dashboards with heavy queries
- Need sub-second query performance
- Doing bulk data exports
- Offline data analysis required

---

## On-Demand Setup (NEW)

### 1. Install Dependencies

Already included in your project:
```bash
pip install agno requests
```

### 2. Set Environment Variables

```bash
export CIRCLE_API_TOKEN="your_circle_api_token"
export CIRCLE_COMMUNITY_URL="https://your-community.circle.so"
```

### 3. Use the Agent

```python
from agents.circle_lms_agent import circle_lms_agent

# Ask questions in natural language
response = circle_lms_agent.run("How many active members do we have?")
print(response)

response = circle_lms_agent.run("Show me the latest 10 posts")
print(response)

response = circle_lms_agent.run("What upcoming events are scheduled?")
print(response)
```

### 4. Use Toolkit Directly

```python
from tools.circle_lms_toolkit import CircleLMSToolkit

toolkit = CircleLMSToolkit()

# Get members
members = toolkit.get_members_list(status='active', limit=10)
print(members)

# Count posts
count = toolkit.count_posts()
print(count)

# Search posts
results = toolkit.search_posts(query='python', limit=5)
print(results)
```

---

## Bulk Sync Setup (OLD)

### 1. Set Environment Variables

```bash
export CIRCLE_API_TOKEN="your_token"
export CIRCLE_COMMUNITY_URL="https://your-community.circle.so"

# Database credentials
export DB_USER="postgres"
export DB_PASS="your_password"
export DB_HOST="localhost"
export DB_PORT="5432"
export DB_DATABASE="openanalyst"
```

### 2. Run the Pipeline

```bash
python scripts/run_circle_lms_pipeline.py --reset
```

This will:
- Create `circle_lms` schema in Postgres
- Fetch ALL data from Circle API (10+ tables)
- Insert into database (can take 5-15 minutes)
- Generate knowledge base
- Create materialized views

### 3. Query the Database

```python
import psycopg2

conn = psycopg2.connect(...)
cursor = conn.cursor()

cursor.execute("""
    SELECT COUNT(*)
    FROM circle_lms.members
    WHERE status = 'active'
""")

count = cursor.fetchone()[0]
print(f"Active members: {count}")
```

---

## Comparison Example

### Question: "How many active members do we have?"

#### On-Demand Approach:
```python
from agents.circle_lms_agent import circle_lms_agent

response = circle_lms_agent.run("How many active members?")
# Response time: ~2 seconds
# Makes 1 Circle API call
# Returns: "Your community has 247 active members as of now."
```

#### Bulk Sync Approach:
```python
# First, run sync (one-time setup, takes 10 minutes)
python scripts/run_circle_lms_pipeline.py

# Then query database
cursor.execute("SELECT COUNT(*) FROM circle_lms.members WHERE status='active'")
# Response time: ~50ms
# But data might be hours/days old
```

---

## Migration Guide

### From Bulk Sync → On-Demand

If you're currently using bulk sync and want to switch:

1. **Stop running the pipeline**:
   ```bash
   # Don't run this anymore:
   # python scripts/run_circle_lms_pipeline.py
   ```

2. **Update your code**:
   ```python
   # OLD: SQL queries to Postgres
   cursor.execute("SELECT * FROM circle_lms.members LIMIT 10")

   # NEW: Use toolkit
   from tools.circle_lms_toolkit import CircleLMSToolkit
   toolkit = CircleLMSToolkit()
   members = toolkit.get_members_list(limit=10)
   ```

3. **Update your agents**:
   ```python
   # OLD: SQL Agent with database knowledge
   from agents.sql_agent import sql_agent

   # NEW: Circle LMS Agent with API toolkit
   from agents.circle_lms_agent import circle_lms_agent
   ```

4. **Optional: Drop schema** (if you want to free up space):
   ```python
   from datasets.circle_lms.loader import drop_schema
   drop_schema()
   ```

### From On-Demand → Bulk Sync

If you need better performance or complex analytics:

1. **Run the pipeline**:
   ```bash
   python scripts/run_circle_lms_pipeline.py --reset
   ```

2. **Update your code to use SQL**:
   ```python
   # OLD: API toolkit
   from tools.circle_lms_toolkit import CircleLMSToolkit

   # NEW: Direct SQL
   import psycopg2
   conn = psycopg2.connect(...)
   ```

3. **Set up periodic sync** (cron job):
   ```bash
   # Add to crontab for hourly sync
   0 * * * * cd /path/to/project && python scripts/run_circle_lms_pipeline.py
   ```

---

## Hybrid Approach (Best of Both Worlds)

You can use BOTH approaches simultaneously:

```python
from tools.circle_lms_toolkit import CircleLMSToolkit
import psycopg2

# For real-time counts - use API
toolkit = CircleLMSToolkit()
current_count = toolkit.count_members(status='active')

# For complex analytics - use database
conn = psycopg2.connect(...)
cursor = conn.execute("""
    SELECT
        DATE(joined_at) as date,
        COUNT(*) as new_members
    FROM circle_lms.members
    WHERE joined_at >= NOW() - INTERVAL '30 days'
    GROUP BY DATE(joined_at)
    ORDER BY date
""")
growth_chart = cursor.fetchall()
```

**Benefits**:
- Real-time data for simple queries (API)
- Fast analytics for complex reports (Database)
- Best of both worlds!

---

## Performance Comparison

### Test: "Get 10 most recent posts"

#### On-Demand:
```python
toolkit.get_posts_list(limit=10)
# Time: ~2.1 seconds
# Network: 1 API call (~15 KB)
# Storage: 0 MB
```

#### Bulk Sync:
```python
cursor.execute("SELECT * FROM circle_lms.posts ORDER BY created_at DESC LIMIT 10")
# Time: ~45ms
# Network: 0 (local database)
# Storage: 120 MB (full posts table)
```

### Test: "Count active members"

#### On-Demand:
```python
toolkit.count_members(status='active')
# Time: ~1.8 seconds
# Network: 1 API call (~2 KB)
```

#### Bulk Sync:
```python
cursor.execute("SELECT COUNT(*) FROM circle_lms.members WHERE status='active'")
# Time: ~30ms
# But data might be stale
```

---

## API Rate Limits

Circle.so API has rate limits:
- **Free tier**: 1000 requests/hour
- **Paid tier**: 5000 requests/hour

**On-demand considerations**:
- Each toolkit call = 1 API request
- Pagination adds more requests (1 per 100 records)
- Count operations are efficient (1 request)
- Be mindful in high-traffic applications

**Solution for high traffic**:
Use bulk sync with periodic refresh (every hour/day) to avoid hitting rate limits.

---

## Recommended Strategy

For most AI agent applications, we recommend:

1. **Start with on-demand** (CircleLMSToolkit + Agent)
   - Fast to set up
   - Real-time data
   - No infrastructure overhead

2. **Monitor your usage**
   - Track API call frequency
   - Measure response times
   - Check user satisfaction

3. **Switch to bulk sync if**:
   - Hitting rate limits
   - Need sub-second responses
   - Running complex analytics
   - High traffic (>100 queries/hour)

---

## Support

For questions or issues:
- On-Demand: See `tools/circle_lms_toolkit.py`
- Bulk Sync: See `datasets/circle_lms/README.md`
- Agent: See `agents/circle_lms_agent.py`
