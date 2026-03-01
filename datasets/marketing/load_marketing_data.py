"""
Load Marketing Campaign Dataset into Doltgres

This script loads a bank marketing campaign dataset into Doltgres
for testing the DxQL Agent system.

Dataset: 17 columns, ~45k rows
Schema: marketing
Table: customers
"""

import pandas as pd
from sqlalchemy import create_engine, text
from pathlib import Path
import sys
from dotenv import load_dotenv

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')

from db.url import get_db_url


def load_marketing_data():
    """Load marketing campaign data into Doltgres."""

    print("\n" + "=" * 80)
    print("LOADING MARKETING CAMPAIGN DATASET INTO DOLTGRES")
    print("=" * 80)

    # Step 1: Read CSV
    print("\n[1/5] Reading CSV file...")
    csv_path = Path(__file__).parent / "marketing-data.csv"

    if not csv_path.exists():
        print(f"[ERROR] CSV file not found at {csv_path}")
        return {"success": False, "error": "CSV file not found"}

    df = pd.read_csv(csv_path)
    print(f"[OK] Loaded {len(df):,} rows with {len(df.columns)} columns")
    print(f"  Columns: {', '.join(df.columns.tolist())}")

    # Step 2: Transform data
    print("\n[2/5] Transforming data...")

    # Convert yes/no to boolean
    bool_cols = ['default', 'housing', 'loan', 'is_success']
    for col in bool_cols:
        if col in df.columns:
            df[col] = df[col].map({'yes': True, 'no': False, 'Yes': True, 'No': False})
            print(f"  [OK] Converted {col} to boolean")

    # Convert numeric columns to proper types
    numeric_cols = ['age', 'balance', 'day', 'duration', 'campaign', 'pdays', 'previous']
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')

    print(f"[OK] Data transformation complete")

    # Step 3: Create schema and engine
    print("\n[3/5] Creating database schema and table...")
    db_url = get_db_url()
    engine = create_engine(db_url)

    with engine.connect() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS marketing"))
        conn.commit()
        print("[OK] Schema 'marketing' created")

        # Create table manually with explicit schema
        create_table_sql = text("""
            CREATE TABLE IF NOT EXISTS marketing.customers (
                age INTEGER,
                job VARCHAR(50),
                marital VARCHAR(20),
                education VARCHAR(20),
                "default" BOOLEAN,
                balance INTEGER,
                housing BOOLEAN,
                loan BOOLEAN,
                contact VARCHAR(20),
                day INTEGER,
                month VARCHAR(10),
                duration INTEGER,
                campaign INTEGER,
                pdays INTEGER,
                previous INTEGER,
                poutcome VARCHAR(20),
                is_success BOOLEAN
            )
        """)
        conn.execute(create_table_sql)
        conn.commit()
        print("[OK] Table 'marketing.customers' created")

    # Step 4: Load data
    print("\n[4/5] Loading data into table...")

    try:
        # Prepare insert statement
        insert_sql = text("""
            INSERT INTO marketing.customers
            (age, job, marital, education, "default", balance, housing, loan,
             contact, day, month, duration, campaign, pdays, previous, poutcome, is_success)
            VALUES
            (:age, :job, :marital, :education, :default, :balance, :housing, :loan,
             :contact, :day, :month, :duration, :campaign, :pdays, :previous, :poutcome, :is_success)
        """)

        # Insert in batches
        batch_size = 500
        total_rows = len(df)
        rows_inserted = 0

        with engine.connect() as conn:
            for i in range(0, total_rows, batch_size):
                batch = df.iloc[i:i+batch_size]
                records = batch.to_dict('records')

                for record in records:
                    conn.execute(insert_sql, record)
                    rows_inserted += 1

                if rows_inserted % 5000 == 0:
                    print(f"  Progress: {rows_inserted:,} / {total_rows:,} rows...")

                # Commit every batch
                conn.commit()

        print(f"[OK] Loaded {rows_inserted:,} rows into marketing.customers")
    except Exception as e:
        print(f"[ERROR] loading data: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}

    # Step 5: Create indexes
    print("\n[5/5] Creating indexes...")

    indexes = [
        ("idx_marketing_age", "age"),
        ("idx_marketing_job", "job"),
        ("idx_marketing_marital", "marital"),
        ("idx_marketing_education", "education"),
        ("idx_marketing_is_success", "is_success"),
        ("idx_marketing_balance", "balance"),
        ("idx_marketing_month", "month"),
    ]

    with engine.connect() as conn:
        for idx_name, col_name in indexes:
            try:
                conn.execute(text(f"""
                    CREATE INDEX IF NOT EXISTS {idx_name}
                    ON marketing.customers({col_name})
                """))
                print(f"  [OK] Created index: {idx_name}")
            except Exception as e:
                print(f"  [WARNING] Could not create index {idx_name}: {str(e)[:80]}")

        conn.commit()

    print("[OK] Indexes created")

    # Step 6: Verify data
    print("\n[VERIFICATION]")
    print("-" * 80)

    with engine.connect() as conn:
        # Row count
        result = conn.execute(text("SELECT COUNT(*) FROM marketing.customers"))
        row_count = result.scalar()
        print(f"  Total rows: {row_count:,}")

        # Sample queries
        print("\n  Sample Queries:")

        # Age distribution
        result = conn.execute(text("""
            SELECT
                CASE
                    WHEN age < 30 THEN '< 30'
                    WHEN age < 40 THEN '30-39'
                    WHEN age < 50 THEN '40-49'
                    WHEN age < 60 THEN '50-59'
                    ELSE '60+'
                END as age_group,
                COUNT(*) as count
            FROM marketing.customers
            GROUP BY age_group
            ORDER BY age_group
        """))
        print("\n  Age Distribution:")
        for row in result:
            print(f"    {row[0]}: {row[1]:,}")

        # Success rate
        result = conn.execute(text("""
            SELECT
                is_success,
                COUNT(*) as count,
                ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM marketing.customers), 2) as percentage
            FROM marketing.customers
            GROUP BY is_success
        """))
        print("\n  Campaign Success Rate:")
        for row in result:
            status = "Success" if row[0] else "Failed"
            print(f"    {status}: {row[1]:,} ({row[2]}%)")

        # Top 5 jobs
        result = conn.execute(text("""
            SELECT job, COUNT(*) as count
            FROM marketing.customers
            GROUP BY job
            ORDER BY count DESC
            LIMIT 5
        """))
        print("\n  Top 5 Jobs:")
        for row in result:
            print(f"    {row[0]}: {row[1]:,}")

    print("\n" + "=" * 80)
    print("[SUCCESS] Marketing dataset loaded successfully!")
    print("=" * 80)
    print(f"\nSchema: marketing")
    print(f"Table: customers")
    print(f"Rows: {row_count:,}")
    print(f"Columns: {len(df.columns)}")
    print(f"\nNext steps:")
    print("  1. Query: SELECT * FROM marketing.customers LIMIT 5;")
    print("  2. Test DxQL Agent with marketing queries")
    print("=" * 80 + "\n")

    return {
        'success': True,
        'schema': 'marketing',
        'table': 'customers',
        'rows': row_count,
        'columns': len(df.columns)
    }


if __name__ == "__main__":
    result = load_marketing_data()
    if not result.get('success'):
        sys.exit(1)
