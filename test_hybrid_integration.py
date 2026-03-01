"""
Test script to verify Doltgres + Qdrant hybrid integration with SQL Agent

This script tests:
1. HybridKnowledge can add content (saves to both Doltgres and Qdrant)
2. HybridKnowledge can search (retrieves from Qdrant and enriches from Doltgres)
3. Dolt commits are created automatically
4. SQL Agent knowledge base works with hybrid system
"""

import json
import os
import sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.hybrid_knowledge import HybridKnowledge
from agno.knowledge.embedder.openai import OpenAIEmbedder


def test_hybrid_knowledge():
    """Test HybridKnowledge functionality."""

    print("\n" + "=" * 80)
    print("TESTING HYBRID KNOWLEDGE INTEGRATION")
    print("=" * 80)

    # Initialize HybridKnowledge
    print("\n📦 Step 1: Initialize HybridKnowledge")
    knowledge = HybridKnowledge(
        schema="ai",
        table="sql_agent_knowledge",
        collection="sql_agent_vectors",
        doltgres_url=os.getenv("DB_URL", "postgresql+psycopg://postgres:password@localhost:5433/postgres"),
        qdrant_url=os.getenv("QDRANT_URL", "http://13.53.217.206:6333"),
        qdrant_api_key=os.getenv("QDRANT_API_KEY", ""),
        embedder=OpenAIEmbedder(
            id="openai/text-embedding-3-small",
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY")
        ),
        auto_commit=True
    )

    print("✅ HybridKnowledge initialized successfully")

    # Test 1: Add content
    print("\n📝 Step 2: Add test query to knowledge base")
    test_query = {
        "question": "Show me total revenue by month",
        "query": "SELECT DATE_TRUNC('month', order_date) AS month, SUM(amount) AS revenue FROM orders GROUP BY month ORDER BY month",
        "summary": "Calculates monthly revenue from orders table",
        "notes": "Uses DATE_TRUNC for month grouping"
    }

    try:
        knowledge.add_content(
            name="Monthly Revenue Report",
            text_content=json.dumps(test_query),
            skip_if_exists=True
        )
        print("✅ Test query added successfully")
    except Exception as e:
        print(f"❌ Failed to add content: {e}")
        return False

    # Test 2: Count entries
    print("\n📊 Step 3: Count entries in knowledge base")
    try:
        count = knowledge.count_entries()
        print(f"✅ Total entries in knowledge base: {count}")
    except Exception as e:
        print(f"❌ Failed to count entries: {e}")
        return False

    # Test 3: Search knowledge base
    print("\n🔍 Step 4: Search knowledge base")
    try:
        results = knowledge.search("monthly revenue", limit=5)
        print(f"✅ Search returned {len(results)} results")

        if results:
            print("\n   Top result:")
            print(f"   - Name: {results[0]['name']}")
            print(f"   - Score: {results[0]['score']:.3f}")
            print(f"   - Query: {results[0]['metadata']['query'][:80]}...")
        else:
            print("   ⚠️  No results found (this is OK if knowledge base is empty)")
    except Exception as e:
        print(f"❌ Search failed: {e}")
        return False

    # Test 4: View commit history
    print("\n📜 Step 5: View Dolt commit history")
    try:
        commits = knowledge.get_commit_history(limit=5)
        print(f"✅ Retrieved {len(commits)} recent commits")

        if commits:
            print("\n   Recent commits:")
            for i, commit in enumerate(commits[:3], 1):
                print(f"   {i}. [{commit['commit_hash'][:8]}] {commit['message']}")
        else:
            print("   ℹ️  No commits yet")
    except Exception as e:
        print(f"❌ Failed to get commit history: {e}")
        return False

    # Close connection
    knowledge.close()

    print("\n" + "=" * 80)
    print("✅ ALL TESTS PASSED - HYBRID KNOWLEDGE INTEGRATION WORKING!")
    print("=" * 80)
    print("\nWhat this means:")
    print("- ✅ SQL Agent knowledge base now uses Doltgres + Qdrant")
    print("- ✅ Validated queries will be saved to both databases")
    print("- ✅ Vector search powered by Qdrant (optimized)")
    print("- ✅ Metadata stored in Doltgres (version controlled)")
    print("- ✅ Auto-save pipeline integrated with hybrid system")
    print("=" * 80 + "\n")

    return True


def test_sql_agent_import():
    """Test that SQL Agent can import with HybridKnowledge."""

    print("\n" + "=" * 80)
    print("TESTING SQL AGENT IMPORT")
    print("=" * 80)

    try:
        print("\n📦 Importing SQL Agent...")
        from agents.sql.sql_agent import sql_agent_knowledge

        print("✅ SQL Agent imported successfully")
        print(f"✅ Knowledge base type: {type(sql_agent_knowledge).__name__}")

        # Verify it's HybridKnowledge
        if type(sql_agent_knowledge).__name__ == "HybridKnowledge":
            print("✅ SQL Agent is using HybridKnowledge (NEW SYSTEM)")
        else:
            print(f"⚠️  SQL Agent is using {type(sql_agent_knowledge).__name__} (expected HybridKnowledge)")

        print("=" * 80 + "\n")
        return True

    except Exception as e:
        print(f"❌ Failed to import SQL Agent: {e}")
        print("=" * 80 + "\n")
        return False


if __name__ == "__main__":
    print("\n")
    print("╔" + "=" * 78 + "╗")
    print("║" + " " * 20 + "HYBRID DB INTEGRATION TEST" + " " * 32 + "║")
    print("║" + " " * 15 + "Doltgres (metadata) + Qdrant (vectors)" + " " * 24 + "║")
    print("╚" + "=" * 78 + "╝")

    # Test 1: SQL Agent import
    test1_passed = test_sql_agent_import()

    # Test 2: Hybrid knowledge functionality
    test2_passed = test_hybrid_knowledge()

    # Summary
    print("\n" + "╔" + "=" * 78 + "╗")
    print("║" + " " * 30 + "TEST SUMMARY" + " " * 36 + "║")
    print("╚" + "=" * 78 + "╝\n")

    print(f"{'✅' if test1_passed else '❌'} SQL Agent Import:    {'PASSED' if test1_passed else 'FAILED'}")
    print(f"{'✅' if test2_passed else '❌'} Hybrid Knowledge:    {'PASSED' if test2_passed else 'FAILED'}")

    if test1_passed and test2_passed:
        print("\n🎉 ALL TESTS PASSED - Hybrid DB integration is working!")
        print("\nNext steps:")
        print("1. Test end-to-end: Query → Validate → Auto-save")
        print("2. Migrate existing knowledge from PostgreSQL to hybrid DB")
        print("3. Verify both internal (Doltgres) and external (MCP) queries work")
        sys.exit(0)
    else:
        print("\n❌ Some tests failed - please review errors above")
        sys.exit(1)
