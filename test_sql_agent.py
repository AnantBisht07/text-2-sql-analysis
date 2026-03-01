"""
Simple test script to query Doltgres via SQL Agent
Run this locally to test without AgentOS UI
"""
import os
import sys

# Set environment variables
os.environ["DB_HOST"] = "localhost"
os.environ["DB_PORT"] = "5433"
os.environ["DB_USER"] = "postgres"
os.environ["DB_PASSWORD"] = "password"
os.environ["DB_DATABASE"] = "postgres"
os.environ["DB_PASS"] = "password"
os.environ["OPENROUTER_API_KEY"] = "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"

# Import agent
from agents.sql.sql_agent import sql_agent

# Test queries
print("=" * 60)
print("Testing SQL Agent with Doltgres")
print("=" * 60)
print()

queries = [
    "How many projects are in the database?",
    "Show me all agno sessions",
    "What tables are available in the ai schema?"
]

for query in queries:
    print(f"\n🔍 Query: {query}")
    print("-" * 60)
    try:
        response = sql_agent.print_response(query, stream=False)
        print()
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    print()
