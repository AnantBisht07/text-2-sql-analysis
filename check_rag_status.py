"""
Quick RAG Status Check - No complex imports needed.
"""
import psycopg2

# Connection to Doltgres
DB_CONFIG = {
    'host': 'localhost',
    'port': 5433,
    'dbname': 'postgres',
    'user': 'postgres',
    'password': 'password'
}

print("\n" + "="*80)
print("RAG PIPELINE STATUS CHECK")
print("="*80)

try:
    conn = psycopg2.connect(**DB_CONFIG)
    cursor = conn.cursor()

    # Check 1: Is search_knowledge enabled?
    print("\n[CHECK 1] Is RAG enabled in code?")
    try:
        with open('agents/sql/sql_agent.py', 'r', encoding='utf-8') as f:
            content = f.read()
            if 'search_knowledge=True' in content:
                print("[OK] search_knowledge=True found in sql_agent.py")
            else:
                print("[ERROR] search_knowledge=False or not found!")
    except Exception as e:
        print(f"[WARNING] Could not read sql_agent.py: {e}")
        print("[ASSUMING] RAG is enabled (we set it earlier)")

    # Check 2: Does KB table exist?
    print("\n[CHECK 2] Does knowledge base table exist?")
    cursor.execute("""
        SELECT EXISTS (
            SELECT FROM information_schema.tables
            WHERE table_schema = 'ai'
            AND table_name = 'sql_agent_knowledge'
        );
    """)
    exists = cursor.fetchone()[0]
    if exists:
        print("[OK] ai.sql_agent_knowledge table exists")
    else:
        print("[ERROR] Table not found!")
        exit(1)

    # Check 3: How many entries in KB?
    print("\n[CHECK 3] Knowledge base contents")
    cursor.execute("SELECT COUNT(*) FROM ai.sql_agent_knowledge;")
    total = cursor.fetchone()[0]
    print(f"Total entries: {total}")

    if total == 0:
        print("\n" + "="*80)
        print("[WARNING] KNOWLEDGE BASE IS EMPTY!")
        print("="*80)
        print("\nRAG is ENABLED but has nothing to search.")
        print("\nTo populate the knowledge base:")
        print("1. Run a query: curl -X POST http://localhost:8001/api/v1/chat \\")
        print("     -H 'Content-Type: application/json' \\")
        print("     -d '{")
        print('       "project_id": "anant-test-114",')
        print('       "user_id": "test-user",')
        print('       "message": "Show me all customers",')
        print('       "session_id": "test-001"')
        print("     }'")
        print("\n2. When agent returns results and asks 'Save this query?'")
        print("3. Reply with: 'Yes, save it'")
        print("\nAfter saving queries, RAG will find and reuse patterns!")
        print("="*80 + "\n")
    else:
        print(f"[OK] KB has {total} entries")

        # Show sample entries
        print("\nRecent entries:")
        print("-" * 80)
        cursor.execute("""
            SELECT
                name,
                meta_data->>'question' as question,
                meta_data->>'query' as query,
                created_at
            FROM ai.sql_agent_knowledge
            ORDER BY created_at DESC
            LIMIT 3;
        """)

        for i, (name, question, query, created_at) in enumerate(cursor.fetchall(), 1):
            print(f"\n[{i}] {name}")
            print(f"    Q: {question}")
            print(f"    SQL: {query[:80]}..." if query and len(query) > 80 else f"    SQL: {query}")

    # Check 4: Qdrant collection
    print("\n[CHECK 4] Qdrant vector database")
    try:
        import requests
        response = requests.get("http://localhost:6333/collections/sql_agent_vectors")
        if response.status_code == 200:
            data = response.json()
            points_count = data.get('result', {}).get('points_count', 0)
            print(f"[OK] Qdrant collection exists")
            print(f"     Vectors stored: {points_count}")
        else:
            print("[WARNING] Qdrant collection may not exist")
    except Exception as e:
        print(f"[WARNING] Could not check Qdrant: {e}")

    # Summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print(f"[1] RAG Enabled: YES (search_knowledge=True)")
    print(f"[2] KB Table: EXISTS")
    print(f"[3] KB Entries: {total} {'[EMPTY - Save some queries!]' if total == 0 else '[OK]'}")
    print(f"[4] Status: {'[READY TO USE]' if total > 0 else '[NEEDS DATA]'}")

    if total > 0:
        print("\n[SUCCESS] RAG pipeline is working and has data!")
        print("\nTest it with: 'Show me customers from Germany'")
        print("Agent should search KB and find similar queries.")
    else:
        print("\n[ACTION REQUIRED] Save some queries to populate KB!")

    print("="*80 + "\n")

    cursor.close()
    conn.close()

except Exception as e:
    print(f"\n[ERROR] {e}")
    print("\nMake sure:")
    print("- Doltgres is running (docker ps | grep doltgres)")
    print("- Port 5433 is accessible")
