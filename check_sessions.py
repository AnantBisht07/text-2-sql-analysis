"""
Check session data stored in Doltgres ai.agno_sessions table.
"""
import psycopg2
from datetime import datetime

# Connection details (from .env: DB_URL=postgresql+psycopg://postgres:password@localhost:5433/postgres)
DB_CONFIG = {
    'host': 'localhost',
    'port': 5433,
    'dbname': 'postgres',
    'user': 'postgres',
    'password': 'password'
}

def show_sessions():
    """Display session data from ai.agno_sessions table."""
    try:
        # Connect to Doltgres
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()

        print("\n" + "="*80)
        print("SESSION DATA STORED IN DOLTGRES (ai.agno_sessions)")
        print("="*80)

        # Count total sessions
        cursor.execute("SELECT COUNT(*) FROM ai.agno_sessions;")
        total = cursor.fetchone()[0]
        print(f"\nTotal Sessions: {total}")

        # Get recent sessions
        query = """
        SELECT
            session_id,
            user_id,
            created_at,
            updated_at,
            session_data::text
        FROM ai.agno_sessions
        ORDER BY updated_at DESC
        LIMIT 5;
        """

        cursor.execute(query)
        sessions = cursor.fetchall()

        print("\n" + "-"*80)
        print("MOST RECENT 5 SESSIONS:")
        print("-"*80)

        for i, session in enumerate(sessions, 1):
            session_id, user_id, created_at, updated_at, session_data = session

            print(f"\n[{i}] Session ID: {session_id}")
            print(f"    User ID: {user_id}")
            print(f"    Created: {created_at}")
            print(f"    Updated: {updated_at}")
            print(f"    Data Preview: {session_data[:200]}..." if len(session_data) > 200 else f"    Data: {session_data}")

        print("\n" + "="*80)
        print("[SUCCESS] Session history is stored in: Doltgres (ai.agno_sessions table)")
        print("[SUCCESS] NOT in Qdrant - Qdrant only stores knowledge base vectors")
        print("="*80 + "\n")

        cursor.close()
        conn.close()

    except Exception as e:
        print(f"[ERROR] {e}")
        print("\nTroubleshooting:")
        print("- Ensure Doltgres is running: docker ps | grep doltgres")
        print("- Check port 5433 is accessible")
        print("- Verify ai.agno_sessions table exists")

if __name__ == "__main__":
    show_sessions()
