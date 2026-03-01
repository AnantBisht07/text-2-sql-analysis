"""
Marketing Data Loader using raw SQL
Works around Doltgres compatibility issues with parameterized queries
"""

import psycopg2
import csv
from pathlib import Path
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

def escape_sql_string(value):
    """Escape single quotes for SQL"""
    if value is None or value == '':
        return 'NULL'
    return f"'{str(value).replace(chr(39), chr(39)+chr(39))}'"  # Escape single quotes

def load_marketing_data():
    """Load marketing data using raw SQL INSERT statements"""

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

    # Create schema and table
    print("\n[2/4] Creating schema and table...")
    cursor.execute("CREATE SCHEMA IF NOT EXISTS marketing")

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
    print("[OK] Table ready")

    # Check if table already has data
    cursor.execute("SELECT COUNT(*) FROM marketing.customers")
    existing_count = cursor.fetchone()[0]
    if existing_count > 0:
        print(f"[WARNING] Table already has {existing_count:,} rows. Skipping load.")
        print("To reload, manually run: DROP TABLE marketing.customers;")
        cursor.close()
        conn.close()
        return {'success': True, 'rows': existing_count, 'skipped': True}

    # Load data
    print("\n[3/4] Loading data from CSV...")
    csv_path = Path(__file__).parent / "marketing-data.csv"

    rows_loaded = 0
    batch_size = 100
    batch = []

    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Build INSERT statement for this row
            values = (
                f"{row['age']}",
                escape_sql_string(row['job']),
                escape_sql_string(row['marital']),
                escape_sql_string(row['education']),
                escape_sql_string(row['default']),
                f"{row['balance']}",
                escape_sql_string(row['housing']),
                escape_sql_string(row['loan']),
                escape_sql_string(row['contact']),
                f"{row['day']}",
                escape_sql_string(row['month']),
                f"{row['duration']}",
                f"{row['campaign']}",
                f"{row['pdays']}",
                f"{row['previous']}",
                escape_sql_string(row['poutcome']),
                escape_sql_string(row['is_success'])
            )

            insert_sql = f"""
                INSERT INTO marketing.customers
                VALUES ({', '.join(values)})
            """

            batch.append(insert_sql)

            # Execute batch
            if len(batch) >= batch_size:
                for sql in batch:
                    cursor.execute(sql)
                conn.commit()
                rows_loaded += len(batch)
                print(f"  Progress: {rows_loaded:,} rows loaded...")
                batch = []

        # Execute remaining batch
        if batch:
            for sql in batch:
                cursor.execute(sql)
            conn.commit()
            rows_loaded += len(batch)

    print(f"[OK] Loaded {rows_loaded:,} rows")

    # Create indexes
    print("\n[4/4] Creating indexes...")
    indexes = [
        ("idx_marketing_age", "age"),
        ("idx_marketing_job", "job"),
        ("idx_marketing_is_success", "is_success"),
        ("idx_marketing_balance", "balance")
    ]

    for idx_name, col in indexes:
        try:
            cursor.execute(f"CREATE INDEX {idx_name} ON marketing.customers({col})")
            print(f"  [OK] Index {idx_name}")
        except Exception as e:
            print(f"  [WARNING] {str(e)[:60]}")

    conn.commit()

    # Verify and show sample
    cursor.execute("SELECT COUNT(*) FROM marketing.customers")
    count = cursor.fetchone()[0]

    print("\nSample data:")
    cursor.execute("SELECT age, job, marital, is_success FROM marketing.customers LIMIT 5")
    for row in cursor.fetchall():
        print(f"  Age: {row[0]}, Job: {row[1]}, Marital: {row[2]}, Success: {row[3]}")

    # Show stats
    print("\nData Summary:")
    cursor.execute("SELECT is_success, COUNT(*) FROM marketing.customers GROUP BY is_success")
    for row in cursor.fetchall():
        print(f"  Success={row[0]}: {row[1]:,} rows")

    cursor.close()
    conn.close()

    print("\n" + "=" * 80)
    print(f"[SUCCESS] Loaded {count:,} rows into marketing.customers")
    print("=" * 80)
    print("\nNext steps:")
    print("  1. Test query: SELECT * FROM marketing.customers WHERE age > 50 LIMIT 10;")
    print("  2. Review SQL Agent integration points")
    print("=" * 80 + "\n")

    return {'success': True, 'rows': count}


if __name__ == "__main__":
    try:
        result = load_marketing_data()
        if not result.get('success'):
            exit(1)
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()
        exit(1)
