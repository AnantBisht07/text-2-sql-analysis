"""
Load API Analytics CSV Data into PostgreSQL
============================================

This script loads the following CSV files into the analytics schema:
1. daily-usage-report.csv → analytics.daily_usage
2. openrouter-costs-2026-01-31.csv → analytics.api_keys
3. Top_5_Users.csv → analytics.top_users
4. user-breakdown-summary.csv → analytics.user_breakdown

Usage:
    python scripts/load_analytics_data.py

Environment Variables Required:
    DB_HOST, DB_PORT, DB_USER, DB_PASS, DB_NAME (or DB_URL)
"""

import os
import csv
import psycopg
from datetime import datetime, date
from decimal import Decimal
from pathlib import Path
from typing import List, Dict, Any
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from db.url import get_db_url


def get_db_connection():
    """Get PostgreSQL database connection."""
    db_url = get_db_url()
    # Fix SQLAlchemy format to plain PostgreSQL format
    db_url = db_url.replace('postgresql+psycopg://', 'postgresql://')
    return psycopg.connect(db_url)


def clean_number(value: str) -> float:
    """Clean numeric values from CSV (remove commas, handle empty)."""
    if not value or value.strip() == '':
        return 0
    # Remove commas and convert to float
    return float(value.replace(',', ''))


def load_daily_usage(conn, csv_path: str):
    """
    Load daily usage data from CSV.

    CSV Format: Date,Total Requests,Total Credits
    """
    print(f"📊 Loading daily usage data from {csv_path}...")

    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        rows_loaded = 0

        for row in reader:
            # Skip total row and empty rows
            if row['Date'].upper() in ['TOTAL', ''] or not row['Date'].strip():
                continue

            try:
                # Parse date (format: 2026-01-01)
                usage_date = datetime.strptime(row['Date'].strip(), '%Y-%m-%d').date()
                total_requests = int(clean_number(row['Total Requests']))
                total_credits = Decimal(str(clean_number(row['Total Credits'])))

                # Insert or update
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO analytics.daily_usage (date, total_requests, total_credits)
                        VALUES (%s, %s, %s)
                        ON CONFLICT (date) DO UPDATE
                        SET total_requests = EXCLUDED.total_requests,
                            total_credits = EXCLUDED.total_credits,
                            updated_at = NOW()
                    """, (usage_date, total_requests, total_credits))

                rows_loaded += 1

            except Exception as e:
                print(f"⚠️  Error loading row {row}: {e}")
                continue

        conn.commit()
        print(f"✅ Loaded {rows_loaded} daily usage records")


def load_api_keys(conn, csv_path: str, snapshot_date: date):
    """
    Load API key usage data from CSV.

    CSV Format: key_number,key_name,key_prefix,status,usage_dollars,limit_dollars,balance_dollars,is_free_tier,rate_limit
    """
    print(f"🔑 Loading API keys data from {csv_path}...")

    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        rows_loaded = 0

        for row in reader:
            # Skip total/generated rows and empty rows
            if not row.get('key_number') or row['key_number'].upper() in ['TOTAL', 'GENERATED', '']:
                continue

            try:
                key_number = int(row['key_number'])
                key_name = row['key_name'].strip()
                key_prefix = row['key_prefix'].strip()
                status = row['status'].strip()
                usage_dollars = Decimal(str(clean_number(row['usage_dollars']))) if row['usage_dollars'] else Decimal('0')
                limit_dollars = row['limit_dollars'].strip() if row['limit_dollars'] else None
                balance_dollars = row['balance_dollars'].strip() if row['balance_dollars'] else None
                is_free_tier = row.get('is_free_tier', '').strip() if row.get('is_free_tier') else None
                rate_limit = row['rate_limit'].strip() if row['rate_limit'] else None

                # Insert or update
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO analytics.api_keys (
                            key_number, key_name, key_prefix, status, usage_dollars,
                            limit_dollars, balance_dollars, is_free_tier, rate_limit, snapshot_date
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (key_name, snapshot_date) DO UPDATE
                        SET key_number = EXCLUDED.key_number,
                            status = EXCLUDED.status,
                            usage_dollars = EXCLUDED.usage_dollars,
                            updated_at = NOW()
                    """, (key_number, key_name, key_prefix, status, usage_dollars,
                          limit_dollars, balance_dollars, is_free_tier, rate_limit, snapshot_date))

                rows_loaded += 1

            except Exception as e:
                print(f"⚠️  Error loading row {row}: {e}")
                continue

        conn.commit()
        print(f"✅ Loaded {rows_loaded} API key records")


def load_top_users(conn, csv_path: str, snapshot_date: date):
    """
    Load top users data from CSV.

    CSV Format: Email,Requests,Credits
    """
    print(f"👥 Loading top users data from {csv_path}...")

    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        rows_loaded = 0
        rank = 1

        for row in reader:
            if not row.get('Email') or not row['Email'].strip():
                continue

            try:
                email = row['Email'].strip()
                total_requests = int(clean_number(row['Requests']))
                total_credits = Decimal(str(clean_number(row['Credits'])))

                # Insert or update
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO analytics.top_users (
                            email, total_requests, total_credits, snapshot_date, rank
                        )
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (email, snapshot_date) DO UPDATE
                        SET total_requests = EXCLUDED.total_requests,
                            total_credits = EXCLUDED.total_credits,
                            rank = EXCLUDED.rank,
                            updated_at = NOW()
                    """, (email, total_requests, total_credits, snapshot_date, rank))

                rows_loaded += 1
                rank += 1

            except Exception as e:
                print(f"⚠️  Error loading row {row}: {e}")
                continue

        conn.commit()
        print(f"✅ Loaded {rows_loaded} top user records")


def load_user_breakdown(conn, csv_path: str, snapshot_date: date):
    """
    Load user breakdown data from CSV.

    CSV Format: Metric,Total,Test Users,Genuine Users
    """
    print(f"📈 Loading user breakdown data from {csv_path}...")

    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        rows_loaded = 0

        for row in reader:
            if not row.get('Metric') or not row['Metric'].strip():
                continue

            try:
                metric = row['Metric'].strip()
                total = int(clean_number(row['Total'])) if row['Total'] else None
                test_users = int(clean_number(row['Test Users'])) if row['Test Users'] else None
                genuine_users = int(clean_number(row['Genuine Users'])) if row['Genuine Users'] else None

                # Insert or update
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO analytics.user_breakdown (
                            metric, total, test_users, genuine_users, snapshot_date
                        )
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (metric, snapshot_date) DO UPDATE
                        SET total = EXCLUDED.total,
                            test_users = EXCLUDED.test_users,
                            genuine_users = EXCLUDED.genuine_users,
                            updated_at = NOW()
                    """, (metric, total, test_users, genuine_users, snapshot_date))

                rows_loaded += 1

            except Exception as e:
                print(f"⚠️  Error loading row {row}: {e}")
                continue

        conn.commit()
        print(f"✅ Loaded {rows_loaded} user breakdown records")


def refresh_materialized_views(conn):
    """Refresh materialized views for analytics."""
    print("🔄 Refreshing materialized views...")

    with conn.cursor() as cur:
        cur.execute("REFRESH MATERIALIZED VIEW analytics.weekly_aggregates")

    conn.commit()
    print("✅ Materialized views refreshed")


def main():
    """Main execution function."""
    print("=" * 80)
    print("OpenAnalyst API Analytics Data Loader")
    print("=" * 80)

    # Define CSV file paths (relative to project root)
    base_path = Path("/app")
    csv_files = {
        'daily_usage': base_path / 'daily-usage-report.csv',
        'api_keys': base_path / 'openrouter-costs-2026-01-31.csv',
        'top_users': base_path / 'Top_5_Users.csv',
        'user_breakdown': base_path / 'user-breakdown-summary.csv'
    }

    # Verify all CSV files exist
    print("\n📂 Checking CSV files...")
    for name, path in csv_files.items():
        if not path.exists():
            print(f"❌ Missing: {path}")
            sys.exit(1)
        print(f"✅ Found: {path}")

    # Snapshot date (use today or from filename)
    snapshot_date = date(2026, 1, 31)  # From openrouter-costs filename
    print(f"\n📅 Snapshot date: {snapshot_date}")

    # Connect to database
    print("\n🔌 Connecting to database...")
    try:
        conn = get_db_connection()
        print("✅ Database connected")
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        sys.exit(1)

    try:
        # Load each CSV file
        print("\n" + "=" * 80)
        load_daily_usage(conn, csv_files['daily_usage'])

        print("\n" + "=" * 80)
        load_api_keys(conn, csv_files['api_keys'], snapshot_date)

        print("\n" + "=" * 80)
        load_top_users(conn, csv_files['top_users'], snapshot_date)

        print("\n" + "=" * 80)
        load_user_breakdown(conn, csv_files['user_breakdown'], snapshot_date)

        print("\n" + "=" * 80)
        refresh_materialized_views(conn)

        # Show summary
        print("\n" + "=" * 80)
        print("📊 Data Load Summary")
        print("=" * 80)

        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM analytics.daily_usage")
            print(f"Daily Usage Records: {cur.fetchone()[0]}")

            cur.execute("SELECT COUNT(*) FROM analytics.api_keys WHERE snapshot_date = %s", (snapshot_date,))
            print(f"API Keys Records: {cur.fetchone()[0]}")

            cur.execute("SELECT COUNT(*) FROM analytics.top_users WHERE snapshot_date = %s", (snapshot_date,))
            print(f"Top Users Records: {cur.fetchone()[0]}")

            cur.execute("SELECT COUNT(*) FROM analytics.user_breakdown WHERE snapshot_date = %s", (snapshot_date,))
            print(f"User Breakdown Records: {cur.fetchone()[0]}")

        print("\n✅ All data loaded successfully!")
        print("=" * 80)

    except Exception as e:
        print(f"\n❌ Error during data load: {e}")
        conn.rollback()
        sys.exit(1)
    finally:
        conn.close()


if __name__ == '__main__':
    main()
