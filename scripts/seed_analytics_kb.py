#!/usr/bin/env python3
"""
Seed Analytics Knowledge Base with Example Queries
===================================================

Adds example queries to the analytics knowledge base so the SQL Agent
learns which tables to use for different types of analytics questions.
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import json
from sqlalchemy import text
from agno.utils.log import logger
from db.session import get_db_url
from agno.knowledge.embedder.openai import OpenAIEmbedder
import os

# Analytics query examples organized by use case
ANALYTICS_EXAMPLES = [
    # Daily Usage Trends
    {
        "name": "Analytics - Last 7 Days Usage",
        "question": "Show me the last 7 days of daily usage",
        "query": "SELECT date, total_requests, total_credits FROM analytics.daily_usage ORDER BY date DESC LIMIT 7",
        "tables": ["analytics.daily_usage"],
        "summary": "Fetches daily usage statistics for the most recent week",
        "notes": "Use daily_usage table for daily trends. Order by date DESC for most recent first.",
        "categories": ["daily_usage", "trends", "usage"]
    },
    {
        "name": "Analytics - Daily Usage Last 30 Days",
        "question": "What's the daily usage for the last month",
        "query": "SELECT date, total_requests, total_credits FROM analytics.daily_usage WHERE date >= CURRENT_DATE - INTERVAL '30 days' ORDER BY date DESC",
        "tables": ["analytics.daily_usage"],
        "summary": "Fetches daily usage for the past 30 days",
        "notes": "Use date filtering with INTERVAL for time ranges",
        "categories": ["daily_usage", "trends", "monthly"]
    },

    # Moving Averages
    {
        "name": "Analytics - 7-Day Moving Average",
        "question": "Calculate 7-day moving average of requests",
        "query": """SELECT
    date,
    total_requests,
    AVG(total_requests) OVER (ORDER BY date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) as ma_7d
FROM analytics.daily_usage
ORDER BY date DESC
LIMIT 30""",
        "tables": ["analytics.daily_usage"],
        "summary": "Calculates 7-day moving average to smooth trends",
        "notes": "Use window function with ROWS BETWEEN for moving averages",
        "categories": ["daily_usage", "moving_average", "trends"]
    },

    # API Key Analysis
    {
        "name": "Analytics - API Keys Cost Distribution",
        "question": "Which API keys cost the most",
        "query": "SELECT key_name, usage_dollars, status FROM analytics.api_keys WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM analytics.api_keys) AND status = 'Active' ORDER BY usage_dollars DESC",
        "tables": ["analytics.api_keys"],
        "summary": "Shows cost distribution across active API keys",
        "notes": "Use api_keys table for key-level cost analysis. Filter by status='Active' and latest snapshot_date.",
        "categories": ["api_keys", "cost", "distribution"]
    },
    {
        "name": "Analytics - API Key Load Balance",
        "question": "Are my API keys balanced",
        "query": """SELECT
    key_name,
    usage_dollars,
    ROUND(usage_dollars * 100.0 / SUM(usage_dollars) OVER (), 2) as pct_of_total
FROM analytics.api_keys
WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM analytics.api_keys)
  AND status = 'Active'
ORDER BY usage_dollars DESC""",
        "tables": ["analytics.api_keys"],
        "summary": "Shows percentage distribution of costs across keys",
        "notes": "Use window function SUM() OVER () for percentage calculations",
        "categories": ["api_keys", "load_balancing", "cost"]
    },

    # Top Users
    {
        "name": "Analytics - Top 5 Users by Requests",
        "question": "Who are my top users",
        "query": "SELECT email, total_requests, total_credits, rank FROM analytics.top_users WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM analytics.top_users) ORDER BY rank LIMIT 5",
        "tables": ["analytics.top_users"],
        "summary": "Identifies top 5 power users by request volume",
        "notes": "Use top_users table for power user analysis. Filter by latest snapshot_date.",
        "categories": ["users", "top_users", "requests"]
    },

    # User Segmentation
    {
        "name": "Analytics - Test vs Genuine Users",
        "question": "Compare test users vs genuine users",
        "query": "SELECT metric, total, test_users, genuine_users FROM analytics.user_breakdown WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM analytics.user_breakdown) ORDER BY metric",
        "tables": ["analytics.user_breakdown"],
        "summary": "Shows segmentation of test vs genuine user behavior",
        "notes": "Use user_breakdown table for test vs genuine analysis",
        "categories": ["users", "segmentation", "test_vs_genuine"]
    },
    {
        "name": "Analytics - Cost Efficiency by User Segment",
        "question": "What's the cost per request for each user type",
        "query": """SELECT
    'Genuine Users' as segment,
    (SELECT genuine_users FROM analytics.user_breakdown WHERE metric = 'Credits Used') as credits,
    (SELECT genuine_users FROM analytics.user_breakdown WHERE metric = 'Requests') as requests,
    ROUND((SELECT genuine_users FROM analytics.user_breakdown WHERE metric = 'Credits Used')::numeric /
          (SELECT genuine_users FROM analytics.user_breakdown WHERE metric = 'Requests'), 4) as cost_per_request
UNION ALL
SELECT
    'Test Users',
    (SELECT test_users FROM analytics.user_breakdown WHERE metric = 'Credits Used'),
    (SELECT test_users FROM analytics.user_breakdown WHERE metric = 'Requests'),
    ROUND((SELECT test_users FROM analytics.user_breakdown WHERE metric = 'Credits Used')::numeric /
          (SELECT test_users FROM analytics.user_breakdown WHERE metric = 'Requests'), 4)""",
        "tables": ["analytics.user_breakdown"],
        "summary": "Calculates cost efficiency for test vs genuine users",
        "notes": "Divide Credits Used by Requests to get cost per request",
        "categories": ["users", "cost_efficiency", "segmentation"]
    },

    # Weekly Aggregates
    {
        "name": "Analytics - Weekly Usage Trend",
        "question": "Show me weekly usage trends",
        "query": "SELECT week_start, weekly_requests, weekly_credits, avg_daily_requests FROM analytics.weekly_aggregates ORDER BY week_start DESC LIMIT 8",
        "tables": ["analytics.weekly_aggregates"],
        "summary": "Shows weekly usage statistics",
        "notes": "Use weekly_aggregates materialized view for weekly trends",
        "categories": ["weekly_usage", "trends", "aggregates"]
    },
    {
        "name": "Analytics - Week-over-Week Growth",
        "question": "What's the weekly growth rate",
        "query": """SELECT
    week_start,
    weekly_requests,
    LAG(weekly_requests) OVER (ORDER BY week_start) as prev_week_requests,
    ROUND((weekly_requests - LAG(weekly_requests) OVER (ORDER BY week_start)) * 100.0 /
          LAG(weekly_requests) OVER (ORDER BY week_start), 2) as growth_rate_pct
FROM analytics.weekly_aggregates
ORDER BY week_start DESC""",
        "tables": ["analytics.weekly_aggregates"],
        "summary": "Calculates week-over-week growth rate",
        "notes": "Use LAG() window function to compare with previous week",
        "categories": ["weekly_usage", "growth_rate", "trends"]
    },

    # Anomaly Detection
    {
        "name": "Analytics - Usage Anomalies",
        "question": "Find anomalies in daily usage",
        "query": """WITH stats AS (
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
ORDER BY date DESC""",
        "tables": ["analytics.daily_usage"],
        "summary": "Detects usage anomalies using Z-score (>2 std dev)",
        "notes": "Use Z-score with CTE for anomaly detection. Threshold is 2 standard deviations.",
        "categories": ["daily_usage", "anomalies", "z_score"]
    },

    # Cost Efficiency
    {
        "name": "Analytics - Cost per Request Trend",
        "question": "Show cost efficiency trend",
        "query": """SELECT
    date,
    total_requests,
    total_credits,
    ROUND(total_credits / total_requests, 4) as cost_per_request,
    AVG(ROUND(total_credits / total_requests, 4)) OVER (
        ORDER BY date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ) as ma_7d_efficiency
FROM analytics.daily_usage
WHERE total_requests > 0
ORDER BY date DESC
LIMIT 30""",
        "tables": ["analytics.daily_usage"],
        "summary": "Shows cost per request with 7-day moving average",
        "notes": "Divide total_credits by total_requests for efficiency. Use moving average to smooth.",
        "categories": ["cost_efficiency", "trends", "daily_usage"]
    },

    # Peak Usage
    {
        "name": "Analytics - Peak Usage Days",
        "question": "Which days had the highest usage",
        "query": "SELECT date, total_requests, total_credits FROM analytics.daily_usage ORDER BY total_requests DESC LIMIT 10",
        "tables": ["analytics.daily_usage"],
        "summary": "Identifies days with highest API usage",
        "notes": "Order by total_requests DESC to find peaks",
        "categories": ["daily_usage", "peak_usage", "trends"]
    },
]


def get_embedder():
    """Initialize OpenRouter embedder for generating embeddings."""
    return OpenAIEmbedder(
        id="openai/text-embedding-3-small",
        api_key=os.getenv("OPENROUTER_API_KEY"),
        base_url="https://openrouter.ai/api/v1"
    )


def seed_analytics_knowledge():
    """Seed the analytics knowledge base with example queries."""
    print("=" * 80)
    print("Seeding Analytics Knowledge Base")
    print("=" * 80)
    print()

    try:
        # Import here to avoid circular dependencies
        from db.demo_db import demo_db

        embedder = get_embedder()
        logger.info("✓ Embedder initialized")

        kb_table = "analytics.analytics_knowledge"
        added_count = 0
        updated_count = 0

        for example in ANALYTICS_EXAMPLES:
            try:
                print(f"Adding: {example['name']}")

                # Create embedding text
                embedding_text = f"{example['question']} {example['query']} {example['summary']} {example['notes']}"
                embedding = embedder.get_embedding(embedding_text)

                # Check if example already exists
                with demo_db.Session() as session:
                    check_sql = f"""
                    SELECT id FROM {kb_table}
                    WHERE name = :name
                    """
                    result = session.execute(text(check_sql), {"name": example["name"]})
                    existing = result.fetchone()

                    if existing:
                        # Update existing
                        update_sql = f"""
                        UPDATE {kb_table}
                        SET
                            content = :content,
                            document = CAST(:document AS jsonb),
                            embedding = CAST(:embedding AS vector)
                        WHERE name = :name
                        """

                        session.execute(text(update_sql), {
                            "name": example["name"],
                            "content": json.dumps(example, ensure_ascii=False),
                            "document": json.dumps(example, ensure_ascii=False),
                            "embedding": str(embedding)
                        })
                        session.commit()
                        print(f"  ✓ Updated existing entry")
                        updated_count += 1
                    else:
                        # Insert new
                        insert_sql = f"""
                        INSERT INTO {kb_table} (
                            name,
                            content,
                            document,
                            embedding,
                            created_at
                        ) VALUES (
                            :name,
                            :content,
                            CAST(:document AS jsonb),
                            CAST(:embedding AS vector),
                            NOW()
                        )
                        """

                        session.execute(text(insert_sql), {
                            "name": example["name"],
                            "content": json.dumps(example, ensure_ascii=False),
                            "document": json.dumps(example, ensure_ascii=False),
                            "embedding": str(embedding)
                        })
                        session.commit()
                        print(f"  ✓ Added new entry")
                        added_count += 1

            except Exception as e:
                print(f"  ✗ Error: {e}")
                import traceback
                traceback.print_exc()

        print()
        print("=" * 80)
        print("Analytics Knowledge Base Seeded!")
        print(f"  Total examples: {len(ANALYTICS_EXAMPLES)}")
        print(f"  New entries added: {added_count}")
        print(f"  Existing entries updated: {updated_count}")
        print("=" * 80)
        print()
        print("✅ The SQL Agent can now query analytics data effectively!")
        print("   It knows to use:")
        print("     - analytics.daily_usage for daily trends")
        print("     - analytics.api_keys for key cost analysis")
        print("     - analytics.top_users for power users")
        print("     - analytics.user_breakdown for segmentation")
        print("     - analytics.weekly_aggregates for weekly trends")
        print()

    except Exception as e:
        print(f"\n✗ Failed to seed knowledge base: {e}")
        import traceback
        traceback.print_exc()
        return False

    return True


if __name__ == "__main__":
    success = seed_analytics_knowledge()
    sys.exit(0 if success else 1)
