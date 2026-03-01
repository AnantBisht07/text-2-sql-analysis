
import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import time

load_dotenv()

user = os.getenv("DB_USER", "ai")
password = os.getenv("DB_PASSWORD", "ai")
host = "127.0.0.1"
port = os.getenv("DB_PORT", "5433")
dbname = os.getenv("DB_NAME", "ai")

db_url = f"postgresql://{user}:{password}@{host}:{port}/{dbname}"
engine = create_engine(db_url)

sql = """
CREATE TABLE IF NOT EXISTS ai.gmail_integration_knowledge (
    id SERIAL PRIMARY KEY,
    action TEXT NOT NULL,
    use_case TEXT NOT NULL,
    params JSONB NOT NULL,
    result_summary TEXT,
    success_count INT DEFAULT 1,
    failure_count INT DEFAULT 0,
    avg_response_time_ms INT,
    last_success_at TIMESTAMP,
    user_id TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    notes TEXT,
    categories TEXT[],
    embedding vector(1536)
);
"""

print("Creating table ai.gmail_integration_knowledge...")
try:
    with engine.connect() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS ai"))
        conn.execute(text(sql))
        conn.commit() # Important for some drivers
    print("SUCCESS: Table created.")
except Exception as e:
    print(f"FAILED: {e}")
