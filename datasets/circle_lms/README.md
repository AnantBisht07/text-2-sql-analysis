# Circle LMS Dataset Integration

This dataset integrates Circle.so Learning Management System data into the SQL Agent for querying student progress, course enrollment, community engagement, and event participation.

## Overview

Circle.so is an all-in-one community platform with LMS capabilities. This integration syncs your Circle community data to PostgreSQL, allowing you to query it using natural language through the SQL Agent.

## Features

- Student/member management and analytics
- Course catalog with enrollment tracking
- Lesson-level progress monitoring
- Community posts and engagement metrics
- Event scheduling and attendance tracking
- Pre-built materialized views for common analytics

## Setup

### 1. Get Circle.so API Credentials

1. Log into your Circle community
2. Go to Settings → API
3. Generate a new API token
4. Copy your community URL (e.g., `https://your-community.circle.so`)

### 2. Configure Environment Variables

Add to your `.env` file:

```bash
CIRCLE_API_TOKEN=your_api_token_here
CIRCLE_COMMUNITY_URL=https://your-community.circle.so
```

### 3. Run the Pipeline

```bash
# First time setup
python -m scripts.run_circle_lms_pipeline

# Reset and resync (DESTRUCTIVE)
python -m scripts.run_circle_lms_pipeline --reset

# Skip sync (use existing data)
python -m scripts.run_circle_lms_pipeline --skip-sync

# Skip knowledge base generation
python -m scripts.run_circle_lms_pipeline --skip-kb-generation
```

## Database Schema

The integration creates the following tables in the `circle_lms` schema:

### Core Tables

| Table | Description |
|-------|-------------|
| `members` | Students and community members with profile information |
| `spaces` | Community spaces/groups that organize content |
| `courses` | Learning courses with enrollment and completion data |
| `lessons` | Individual course lessons/sections |
| `enrollments` | Student course enrollments with status tracking |
| `lesson_progress` | Detailed progress for each lesson |
| `posts` | Community posts, discussions, and questions |
| `comments` | Comments and replies on posts |
| `events` | Learning events (webinars, workshops, office hours) |
| `event_rsvps` | Event RSVP responses and attendance |

### Analytics Views (Materialized)

| View | Description |
|------|-------------|
| `course_analytics` | Aggregated course performance metrics |
| `student_analytics` | Aggregated student engagement and progress |

Refresh views after bulk updates:
```sql
SELECT circle_lms.refresh_analytics_views();
```

## Usage with SQL Agent

### Switch to Circle LMS Dataset

```python
from agents.sql.multi_dataset_agent import create_multi_dataset_agent

agent = create_multi_dataset_agent()
response = agent.run("switch to circle_lms dataset")
```

### Sample Queries

```
"How many active students do we have?"
"What's the average course completion rate?"
"Which courses have the highest enrollment?"
"Who are the top 10 most engaged students?"
"Show me students who completed more than 3 courses"
"What's the completion rate for the Python Fundamentals course?"
"Which lessons have the lowest completion rates?"
"How many hours of content have students consumed?"
"Show upcoming events with RSVP counts"
"Which community posts have the most engagement?"
```

## Data Sync Schedule

The pipeline can be scheduled to run periodically:

```bash
# Add to crontab for daily sync at 2 AM
0 2 * * * cd /path/to/project && python -m scripts.run_circle_lms_pipeline --skip-kb-generation
```

## Architecture

```
Circle.so Cloud API
       ↓
   API Sync (CircleLMSLoader)
       ↓
PostgreSQL (circle_lms schema)
       ↓
   SQL Agent Query
       ↓
Knowledge Base (PgVector)
       ↓
   Natural Language Response
```

## Troubleshooting

### Authentication Errors

```
Error: CIRCLE_API_TOKEN is required
```

**Solution:** Ensure your API token is set in `.env` and is valid.

### API Rate Limits

The loader uses pagination (100 records per page) to avoid rate limits. If you hit rate limits:

1. The loader will automatically retry with backoff
2. Consider reducing sync frequency
3. Contact Circle support to increase limits

### Missing Data

If certain tables are empty:

1. Check if your Circle community has that feature enabled
2. Verify API token has correct permissions
3. Check Circle.so API documentation for endpoint availability

## Extending the Integration

### Add Custom Fields

Edit `datasets/circle_lms/create_schema.sql` to add columns:

```sql
ALTER TABLE circle_lms.members
ADD COLUMN custom_field VARCHAR(255);
```

Update `datasets/circle_lms/loader.py` to sync the new field.

### Add Custom Queries

Edit `datasets/circle_lms/semantic_model.py`:

```python
"common_queries": [
    {
        "question": "Your custom question?",
        "sql": "SELECT ... FROM circle_lms...."
    }
]
```

## Performance Optimization

### Indexes

The schema includes optimized indexes on:
- Foreign keys
- Status columns
- Timestamp columns

### Materialized Views

Refresh analytics views after bulk updates:

```sql
SELECT circle_lms.refresh_analytics_views();
```

### Query Tips

- Use `course_analytics` and `student_analytics` views for aggregated queries
- Filter by `status` columns for active records only
- Use date ranges for time-based queries to improve performance

## API Reference

### CircleLMSLoader

```python
from datasets.circle_lms.loader import CircleLMSLoader

loader = CircleLMSLoader(
    api_token="your_token",
    community_url="https://your-community.circle.so"
)

# Sync all data
counts = loader.sync_all()

# Get table counts
stats = loader.get_table_counts()
```

## Support

For issues with:
- **This integration**: Open an issue in this repository
- **Circle.so API**: Contact Circle support or check their docs
- **SQL Agent**: See main project documentation

## License

Same as parent project.
