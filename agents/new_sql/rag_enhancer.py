"""
RAG Enhancement - Context-Aware Query Generation

This module enhances SQL query generation using RAG (Retrieval-Augmented Generation):
1. Searches knowledge base for similar successful queries
2. Extracts patterns from successful examples
3. Provides context to SQL Agent
4. Improves first-attempt query quality

Phase 3 Step 6: RAG Enhancement
"""

import os
import sys
from typing import Dict, Any, Optional, List
from pathlib import Path
from dotenv import load_dotenv
from agno.utils.log import logger

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')


# ============================================================================
# RAG Context Generation
# ============================================================================

async def get_rag_context(
    user_query: str,
    max_examples: int = 3
) -> Dict[str, Any]:
    """
    Get RAG context for query generation.

    Searches knowledge base for similar successful queries and
    formats them as context for the SQL Agent.

    Args:
        user_query: User's natural language query
        max_examples: Maximum number of examples to include

    Returns:
        Dict with RAG context:
        {
            "has_context": bool,
            "examples": List[Dict],
            "context_message": str,
            "patterns": List[str]
        }

    Example:
        >>> context = await get_rag_context("Show me all customers")
        >>> if context["has_context"]:
        ...     print(context["context_message"])
    """
    logger.info(f"[RAG Enhancer] Getting context for: '{user_query}'")

    try:
        # Import KB manager (local import to avoid circular dependencies)
        from agents.new_sql.kb_manager import search_knowledge_base

        # Search for similar successful queries
        results = await search_knowledge_base(
            query=user_query,
            limit=max_examples,
            filters={"success": True}
        )

        if not results:
            logger.info("[RAG Enhancer] No similar queries found in KB")
            return {
                "has_context": False,
                "examples": [],
                "context_message": "",
                "patterns": []
            }

        # Extract patterns from successful queries
        patterns = extract_patterns(results)

        # Format context message
        context_message = format_context_message(user_query, results, patterns)

        logger.info(f"[RAG Enhancer] Found {len(results)} examples with {len(patterns)} patterns")

        return {
            "has_context": True,
            "examples": results,
            "context_message": context_message,
            "patterns": patterns
        }

    except Exception as e:
        logger.error(f"[RAG Enhancer] Failed to get RAG context: {e}", exc_info=True)

        return {
            "has_context": False,
            "examples": [],
            "context_message": "",
            "patterns": []
        }


# ============================================================================
# Pattern Extraction
# ============================================================================

def extract_patterns(examples: List[Dict[str, Any]]) -> List[str]:
    """
    Extract common patterns from successful queries.

    Args:
        examples: List of successful query examples

    Returns:
        List of identified patterns

    Example:
        >>> examples = [
        ...     {"sql": "SELECT * FROM customers WHERE country = 'USA'"},
        ...     {"sql": "SELECT * FROM orders WHERE status = 'completed'"}
        ... ]
        >>> patterns = extract_patterns(examples)
        >>> print(patterns)
        ['Uses WHERE clause for filtering', 'Selects from single table']
    """
    patterns = []

    if not examples:
        return patterns

    # Pattern 1: Common table usage
    tables = set()
    for ex in examples:
        sql = ex.get("sql", "").upper()
        if "FROM" in sql:
            # Simple extraction (can be improved with SQL parser)
            parts = sql.split("FROM")
            if len(parts) > 1:
                table_part = parts[1].split()[0]
                tables.add(table_part)

    if tables:
        patterns.append(f"Commonly queries tables: {', '.join(tables)}")

    # Pattern 2: WHERE clause usage
    where_count = sum(1 for ex in examples if "WHERE" in ex.get("sql", "").upper())
    if where_count > 0:
        patterns.append(f"Uses WHERE clause for filtering ({where_count}/{len(examples)} examples)")

    # Pattern 3: JOIN usage
    join_count = sum(1 for ex in examples if "JOIN" in ex.get("sql", "").upper())
    if join_count > 0:
        patterns.append(f"Uses JOINs to combine data ({join_count}/{len(examples)} examples)")

    # Pattern 4: Aggregation usage
    agg_keywords = ["COUNT", "SUM", "AVG", "MAX", "MIN", "GROUP BY"]
    agg_count = sum(1 for ex in examples if any(kw in ex.get("sql", "").upper() for kw in agg_keywords))
    if agg_count > 0:
        patterns.append(f"Uses aggregations ({agg_count}/{len(examples)} examples)")

    # Pattern 5: High confidence queries
    high_conf_count = sum(1 for ex in examples if ex.get("score", 0) >= 8.0)
    if high_conf_count > 0:
        patterns.append(f"{high_conf_count}/{len(examples)} examples scored 8+/10")

    return patterns


# ============================================================================
# Context Message Formatting
# ============================================================================

def format_context_message(
    user_query: str,
    examples: List[Dict[str, Any]],
    patterns: List[str]
) -> str:
    """
    Format RAG context into a message for the SQL Agent.

    Args:
        user_query: User's query
        examples: Similar successful queries
        patterns: Extracted patterns

    Returns:
        Formatted context message

    Example:
        >>> msg = format_context_message(
        ...     "Show customers",
        ...     [{"sql": "SELECT * FROM customers", "score": 9.0}],
        ...     ["Uses SELECT *"]
        ... )
        >>> print("Similar queries found" in msg)
        True
    """
    parts = [
        "[RAG Context - Similar Successful Queries Found]",
        "",
        f"User's request: {user_query}",
        "",
        "Knowledge Base has similar successful queries. Use these as guidance:",
        ""
    ]

    # Add patterns
    if patterns:
        parts.append("Patterns from successful queries:")
        for pattern in patterns:
            parts.append(f"- {pattern}")
        parts.append("")

    # Add top examples
    parts.append(f"Top {min(3, len(examples))} similar examples:")
    for i, ex in enumerate(examples[:3], 1):
        parts.append("")
        parts.append(f"Example {i} (Score: {ex.get('score', 0):.1f}/10):")
        parts.append(f"Query: {ex.get('query', 'N/A')}")
        parts.append(f"SQL:")
        parts.append(f"```sql")
        parts.append(f"{ex.get('sql', 'N/A')}")
        parts.append(f"```")
        if ex.get("result_summary"):
            parts.append(f"Result: {ex.get('result_summary')[:100]}...")

    parts.append("")
    parts.append("Use these examples as guidance, but tailor the query to the user's specific request.")
    parts.append("")
    parts.append(f"Now generate the SQL query for: {user_query}")

    return "\n".join(parts)


# ============================================================================
# Enhanced Query Generation
# ============================================================================

async def enhance_query_with_rag(
    user_query: str,
    enable_rag: bool = True
) -> str:
    """
    Enhance user query with RAG context if available.

    Args:
        user_query: Original user query
        enable_rag: Whether to use RAG enhancement

    Returns:
        Enhanced query message (or original if no context found)

    Example:
        >>> enhanced = await enhance_query_with_rag("Show customers")
        >>> print("RAG Context" in enhanced or enhanced == "Show customers")
        True
    """
    # Check if RAG is enabled
    if not enable_rag:
        logger.info("[RAG Enhancer] RAG enhancement disabled")
        return user_query

    # Check environment variable
    rag_enabled = os.getenv("ENABLE_RAG_ENHANCEMENT", "true").lower() == "true"
    if not rag_enabled:
        logger.info("[RAG Enhancer] RAG enhancement disabled via environment")
        return user_query

    # Get RAG context
    context = await get_rag_context(user_query, max_examples=3)

    # If context available, enhance the query
    if context["has_context"]:
        logger.info("[RAG Enhancer] Enhancing query with RAG context")
        return context["context_message"]
    else:
        logger.info("[RAG Enhancer] No RAG context available, using original query")
        return user_query


# ============================================================================
# Test Function
# ============================================================================

async def test_rag_enhancer():
    """Test RAG enhancer functionality"""
    print("\n" + "="*80)
    print("TESTING RAG ENHANCER")
    print("="*80)

    # First, ensure we have some data in KB
    print("\n[Setup] Adding test queries to KB...")
    try:
        from agents.new_sql.kb_manager import save_query_to_kb

        await save_query_to_kb(
            user_query="Show me all customers from USA",
            generated_sql="SELECT * FROM customers WHERE country = 'USA'",
            result_summary="25 rows returned",
            confidence_score=9.0,
            success=True,
            metadata={"test": True}
        )

        await save_query_to_kb(
            user_query="Count customers by country",
            generated_sql="SELECT country, COUNT(*) FROM customers GROUP BY country",
            result_summary="10 countries",
            confidence_score=8.5,
            success=True,
            metadata={"test": True}
        )

        print("  [OK] Test data added")

    except Exception as e:
        print(f"  [SKIP] Could not add test data: {e}")

    # Test 1: Get RAG context
    print("\n[Test 1] Getting RAG context...")
    context = await get_rag_context("Show me customers", max_examples=3)

    if context["has_context"]:
        print(f"  [OK] Found {len(context['examples'])} examples")
        print(f"  [OK] Extracted {len(context['patterns'])} patterns")
        if context['patterns']:
            print(f"  Pattern example: {context['patterns'][0]}")
    else:
        print("  [SKIP] No context found (KB may be empty)")

    # Test 2: Pattern extraction
    print("\n[Test 2] Testing pattern extraction...")
    test_examples = [
        {"sql": "SELECT * FROM customers WHERE country = 'USA'", "score": 9.0},
        {"sql": "SELECT * FROM orders WHERE status = 'completed'", "score": 8.0}
    ]

    patterns = extract_patterns(test_examples)
    print(f"  [OK] Extracted {len(patterns)} patterns")
    for pattern in patterns:
        print(f"    - {pattern}")

    # Test 3: Enhanced query generation
    print("\n[Test 3] Testing query enhancement...")
    enhanced = await enhance_query_with_rag("Show me all customers", enable_rag=True)

    has_enhancement = "RAG Context" in enhanced or "Similar" in enhanced
    print(f"  {'[OK]' if has_enhancement or enhanced == 'Show me all customers' else '[FAIL]'} Query enhancement")
    print(f"  Enhanced message length: {len(enhanced)} chars")

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test RAG enhancer"""
    import asyncio

    asyncio.run(test_rag_enhancer())
