"""
Test RAG Pipeline - Verify knowledge base search is working.
"""
import psycopg2
import json
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from core.hybrid_knowledge import HybridKnowledge
from core.config import settings

# Connection to Doltgres
DB_CONFIG = {
    'host': 'localhost',
    'port': 5433,
    'dbname': 'postgres',
    'user': 'postgres',
    'password': 'password'
}

def test_kb_contents():
    """Check what's stored in the knowledge base."""
    print("\n" + "="*80)
    print("TEST 1: KNOWLEDGE BASE CONTENTS")
    print("="*80)

    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()

        # Count total entries
        cursor.execute("SELECT COUNT(*) FROM ai.sql_agent_knowledge;")
        total = cursor.fetchone()[0]
        print(f"\nTotal entries in KB: {total}")

        if total == 0:
            print("\n[WARNING] Knowledge base is EMPTY!")
            print("No queries have been saved yet.")
            print("RAG won't help until you save some queries.")
            return False

        # Show recent entries
        cursor.execute("""
            SELECT
                name,
                meta_data->>'question' as question,
                meta_data->>'query' as query,
                created_at
            FROM ai.sql_agent_knowledge
            ORDER BY created_at DESC
            LIMIT 5;
        """)

        entries = cursor.fetchall()
        print("\nRecent KB entries:")
        print("-" * 80)

        for i, (name, question, query, created_at) in enumerate(entries, 1):
            print(f"\n[{i}] {name}")
            print(f"    Question: {question}")
            print(f"    Query: {query[:100]}..." if query and len(query) > 100 else f"    Query: {query}")
            print(f"    Saved: {created_at}")

        cursor.close()
        conn.close()

        print("\n" + "="*80)
        print("[SUCCESS] Knowledge base has data!")
        print("="*80)
        return True

    except Exception as e:
        print(f"[ERROR] {e}")
        return False


def test_rag_search():
    """Test if RAG search actually works."""
    print("\n" + "="*80)
    print("TEST 2: RAG SEARCH FUNCTIONALITY")
    print("="*80)

    try:
        # Initialize HybridKnowledge (same as agent uses)
        knowledge = HybridKnowledge(
            collection="sql_agent_vectors",
            db_url=settings.DB_URL,
        )

        # Test search
        test_query = "Show me customers from a specific country"
        print(f"\nSearching KB for: '{test_query}'")
        print("-" * 80)

        results = knowledge.search(test_query, limit=3)

        if not results:
            print("\n[WARNING] No results found!")
            print("This could mean:")
            print("1. No similar queries in KB")
            print("2. Embeddings not generated")
            print("3. Qdrant collection empty")
            return False

        print(f"\nFound {len(results)} similar queries:")

        for i, result in enumerate(results, 1):
            # Parse result content
            content = result.content if hasattr(result, 'content') else str(result)
            print(f"\n[{i}] Similarity: {getattr(result, 'score', 'N/A')}")
            print(f"    Content preview: {content[:200]}...")

        print("\n" + "="*80)
        print("[SUCCESS] RAG search is working!")
        print("="*80)
        return True

    except Exception as e:
        print(f"[ERROR] RAG search failed: {e}")
        print("\nPossible issues:")
        print("- Qdrant not running")
        print("- Collection not created")
        print("- OpenRouter API key missing")
        return False


def test_end_to_end():
    """Test full RAG pipeline with agent."""
    print("\n" + "="*80)
    print("TEST 3: END-TO-END RAG PIPELINE")
    print("="*80)

    print("\nTo test the full pipeline with the agent:")
    print("\nUse this curl command:")
    print("-" * 80)
    print("""
curl -X POST http://localhost:8001/api/v1/chat \\
  -H "Content-Type: application/json" \\
  -d '{
    "project_id": "anant-test-114",
    "user_id": "6970d71ded6a259a9d28ec55",
    "message": "Show me customers from Germany",
    "session_id": "test-rag-check"
  }'
    """)
    print("-" * 80)

    print("\nExpected behavior:")
    print("1. Agent receives query: 'Show me customers from Germany'")
    print("2. Agent checks keywords -> No email/Slack keywords")
    print("3. Agent searches KB for similar queries")
    print("4. If found: Uses pattern to generate SQL")
    print("5. If not found: Generates SQL from scratch")
    print("6. Returns results from northwind.customers")

    print("\nCheck agent logs for:")
    print("- 'Searching knowledge base...'")
    print("- 'Found X similar queries'")
    print("- 'Using pattern from KB'")


if __name__ == "__main__":
    print("\n" + "="*80)
    print("RAG PIPELINE VERIFICATION")
    print("="*80)

    # Test 1: Check KB contents
    kb_ok = test_kb_contents()

    # Test 2: Test RAG search
    if kb_ok:
        rag_ok = test_rag_search()
    else:
        print("\n[SKIPPED] RAG search test (KB is empty)")
        rag_ok = False

    # Test 3: Instructions for end-to-end test
    test_end_to_end()

    # Summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print(f"Knowledge Base: {'[OK]' if kb_ok else '[EMPTY]'}")
    print(f"RAG Search: {'[OK]' if rag_ok else '[FAILED]'}")
    print(f"search_knowledge: [ENABLED] (line 450 in sql_agent.py)")

    if kb_ok and rag_ok:
        print("\n[SUCCESS] RAG pipeline is working! Ready to use.")
    elif not kb_ok:
        print("\n[WARNING] Knowledge base is empty. Save some queries first!")
        print("\nTo populate KB:")
        print("1. Run a query via /api/v1/chat")
        print("2. When agent asks 'Save this query?'")
        print("3. Reply 'Yes, save it'")
    else:
        print("\n[ERROR] RAG pipeline has issues. Check logs above.")

    print("="*80 + "\n")
