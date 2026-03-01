# Circle LMS Quick Start

Get up and running with Circle LMS integration in 5 minutes.

## Prerequisites

- PostgreSQL with pgvector extension
- Circle.so community with API access
- Python 3.10+

## Step-by-Step Setup

### 1. Get API Credentials (2 minutes)

1. Visit your Circle community settings: `https://app.circle.so/settings/api`
2. Click "Generate New Token"
3. Copy the token
4. Note your community URL (e.g., `https://my-community.circle.so`)

### 2. Configure Environment (1 minute)

Create or update `.env` in project root:

```bash
# Circle.so Configuration
CIRCLE_API_TOKEN=sk_live_xxxxxxxxxxxxx
CIRCLE_COMMUNITY_URL=https://my-community.circle.so

# PostgreSQL (if not already set)
DATABASE_URL=postgresql://user:password@localhost:5432/dbname
```

### 3. Run the Pipeline (2 minutes)

```bash
# Sync Circle data and generate knowledge base
python -m scripts.run_circle_lms_pipeline
```

This will:
- Create `circle_lms` schema in PostgreSQL
- Sync all members, courses, lessons, posts, events
- Generate SQL knowledge base
- Create analytics views

### 4. Test with SQL Agent (1 minute)

```python
from agents.sql.multi_dataset_agent import create_multi_dataset_agent

agent = create_multi_dataset_agent()

# Switch to Circle LMS
agent.run("switch to circle_lms")

# Ask questions
agent.run("How many students are enrolled?")
agent.run("What's the average course completion rate?")
agent.run("Show me the top 5 most popular courses")
```

## Example Queries

Once setup is complete, you can ask:

### Student Analytics
```
"How many active students?"
"Who joined in the last 30 days?"
"Show students with reputation score above 1000"
```

### Course Performance
```
"Which course has the highest completion rate?"
"Show all courses with less than 50% completion"
"List courses by enrollment count"
```

### Engagement Metrics
```
"Who are the most engaged students?"
"Show posts with more than 50 likes"
"What's the total learning time across all students?"
```

### Progress Tracking
```
"How many lessons has each student completed?"
"Which lessons take the longest to complete?"
"Show students who completed Course X"
```

## Scheduled Sync

For daily updates, add to crontab:

```bash
# Daily sync at 2 AM (skip KB regeneration for speed)
0 2 * * * cd /path/to/project && /path/to/python -m scripts.run_circle_lms_pipeline --skip-kb-generation >> /var/log/circle_lms_sync.log 2>&1
```

## Verify Setup

Run these checks to ensure everything works:

```sql
-- Check schema exists
SELECT schema_name FROM information_schema.schemata WHERE schema_name = 'circle_lms';

-- Check tables have data
SELECT
    'members' as table_name, COUNT(*) as count FROM circle_lms.members
UNION ALL
SELECT 'courses', COUNT(*) FROM circle_lms.courses
UNION ALL
SELECT 'enrollments', COUNT(*) FROM circle_lms.enrollments;

-- Check analytics views
SELECT * FROM circle_lms.course_analytics LIMIT 5;
SELECT * FROM circle_lms.student_analytics LIMIT 5;
```

## Common Issues

### "CIRCLE_API_TOKEN is required"
→ Add token to `.env` file

### "Failed to create schema"
→ Check PostgreSQL connection and permissions

### "No data synced"
→ Verify API token has correct permissions in Circle settings

### Empty tables
→ Check if your Circle community has courses/members/events

## Next Steps

- [Full Documentation](README.md)
- [Schema Reference](create_schema.sql)
- [Semantic Model](semantic_model.py)
- [Pipeline Source](../../scripts/run_circle_lms_pipeline.py)

## Support

Questions? Check the main [README.md](README.md) or open an issue.
