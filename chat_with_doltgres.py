"""
Simple CLI to chat with your Doltgres data via SQL Agent
Run this to bypass AgentOS UI issues
"""
import os
import sys

# Set environment for Doltgres
os.environ["DB_HOST"] = "localhost"
os.environ["DB_PORT"] = "5433"  # Doltgres port on host
os.environ["DB_USER"] = "postgres"
os.environ["DB_PASSWORD"] = "password"
os.environ["DB_DATABASE"] = "postgres"
os.environ["DB_DRIVER"] = "postgresql+psycopg"
os.environ["OPENROUTER_API_KEY"] = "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"

print("=" * 60)
print("💬 Chat with Your Doltgres Data")
print("=" * 60)
print("\nAvailable data:")
print("  • ai.projects (2 rows)")
print("  • ai.agno_sessions (4 rows)")
print("  • ai.agno_spans (96 rows)")
print("  • ai.agno_traces (20 rows)")
print("\nType 'quit' to exit\n")
print("=" * 60)

# Import agent (will work once dependencies are fixed)
try:
    from agents.sql.sql_agent import sql_agent

    while True:
        query = input("\n🔍 Your question: ")
        if query.lower() in ['quit', 'exit', 'q']:
            print("\n👋 Goodbye!")
            break

        if not query.strip():
            continue

        print("\n" + "-" * 60)
        try:
            # Disable session storage to avoid schema issues
            sql_agent.print_response(query, stream=True)
        except Exception as e:
            print(f"❌ Error: {e}")
        print("-" * 60)

except ImportError as e:
    print(f"\n❌ Cannot import agent: {e}")
    print("\nPlease install dependencies first:")
    print("  pip install -r requirements.txt")
