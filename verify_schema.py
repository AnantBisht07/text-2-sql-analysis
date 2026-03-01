
import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()

user = os.getenv("DB_USER", "ai")
password = os.getenv("DB_PASSWORD", "ai")
host = "127.0.0.1" # Force IPv4
port = os.getenv("DB_PORT", "5433")
dbname = os.getenv("DB_NAME", "ai")

db_url = f"postgresql://{user}:{password}@{host}:{port}/{dbname}"
engine = create_engine(db_url)

print(f"Connecting to {db_url}...")

with engine.connect() as conn:
    print("\n--- Schemas ---")
    result = conn.execute(text("SELECT schema_name FROM information_schema.schemata"))
    for row in result:
        print(row[0])

    print("\n--- Tables ---")
    result = conn.execute(text("SELECT table_schema, table_name FROM information_schema.tables WHERE table_schema NOT IN ('information_schema', 'pg_catalog')"))
    rows = result.fetchall()
    if rows:
        for row in rows:
            print(f"{row[0]}.{row[1]}")
    else:
        print("No tables found in user schemas!")
