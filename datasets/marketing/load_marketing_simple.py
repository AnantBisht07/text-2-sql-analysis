"""
Simple Marketing Data Loader using psycopg2 COPY
Works around Doltgres SQL execution issues
"""

import psycopg2
from pathlib import Path
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

def load_marketing_data():
    """Load marketing data using COPY command"""

    print("\n" + "=" * 80)
    print("LOADING MARKETING CAMPAIGN DATASET")
    print("=" * 80)

    # Connect to database
    print("\n[1/4] Connecting to Doltgres...")
    conn = psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=int(os.getenv('DB_PORT', 5433)),
        database=os.getenv('DB_DATABASE', 'postgres'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASS', 'password')
    )
    conn.autocommit = False
    cursor = conn.cursor()
    print("[OK] Connected")

    # Create schema
    print("\n[2/4] Creating schema and table...")
    cursor.execute("CREATE SCHEMA IF NOT EXISTS marketing")

    # Create table (skip if exists for now - user will manually drop if needed)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS marketing.customers (
            age INTEGER,
            job VARCHAR(50),
            marital VARCHAR(20),
            education VARCHAR(20),
            default_flag VARCHAR(5),
            balance INTEGER,
            housing VARCHAR(5),
            loan VARCHAR(5),
            contact VARCHAR(20),
            day INTEGER,
            month VARCHAR(10),
            duration INTEGER,
            campaign INTEGER,
            pdays INTEGER,
            previous INTEGER,
            poutcome VARCHAR(20),
            is_success VARCHAR(5)
        )
    """)
    conn.commit()
    print("[OK] Table created")

    # Load data using COPY
    print("\n[3/4] Loading data...")
    csv_path = Path(__file__).parent / "marketing-data.csv"

    with open(csv_path, 'r') as f:
        # Skip header
        next(f)
        cursor.copy_from(
            f,
            'marketing.customers',
            sep=',',
            columns=('age', 'job', 'marital', 'education', 'default_flag', 'balance',
                    'housing', 'loan', 'contact', 'day', 'month', 'duration',
                    'campaign', 'pdays', 'previous', 'poutcome', 'is_success')
        )

    conn.commit()
    print("[OK] Data loaded")

    # Verify
    print("\n[4/4] Verifying data...")
    cursor.execute("SELECT COUNT(*) FROM marketing.customers")
    count = cursor.fetchone()[0]
    print(f"[OK] Loaded {count:,} rows")

    # Create indexes
    print("\nCreating indexes...")
    indexes = [
        "CREATE INDEX idx_marketing_age ON marketing.customers(age)",
        "CREATE INDEX idx_marketing_job ON marketing.customers(job)",
        "CREATE INDEX idx_marketing_is_success ON marketing.customers(is_success)"
    ]

    for idx_sql in indexes:
        try:
            cursor.execute(idx_sql)
            print(f"  [OK] {idx_sql.split('ON')[0].strip()}")
        except Exception as e:
            print(f"  [WARNING] {str(e)[:60]}")

    conn.commit()

    # Show sample
    print("\nSample data:")
    cursor.execute("SELECT * FROM marketing.customers LIMIT 3")
    for row in cursor.fetchall():
        print(f"  Age: {row[0]}, Job: {row[1]}, Success: {row[16]}")

    cursor.close()
    conn.close()

    print("\n" + "=" * 80)
    print(f"[SUCCESS] Loaded {count:,} rows into marketing.customers")
    print("=" * 80 + "\n")

    return {'success': True, 'rows': count}


if __name__ == "__main__":
    try:
        result = load_marketing_data()
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()
        exit(1)
