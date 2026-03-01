"""
Query Refiner - Iterative Query Improvement

This module analyzes judge feedback and refines SQL queries using:
1. Feedback analysis to identify issues
2. Knowledge base search for similar successful queries
3. RAG-enhanced context for improvement
4. Refinement strategies (syntax fixes, JOIN improvements, etc.)

Phase 3 Step 3: Query Refinement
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
# Feedback Analysis
# ============================================================================

def analyze_feedback(feedback: str, issues: List[str]) -> Dict[str, Any]:
    """
    Analyze judge feedback to identify specific problems.

    Args:
        feedback: Judge's evaluation feedback
        issues: List of identified issues

    Returns:
        Dict with categorized problems:
        {
            "category": "syntax" | "intent" | "quality" | "completeness",
            "problems": List[str],
            "suggestions": List[str]
        }

    Example:
        >>> analysis = analyze_feedback(
        ...     "Query uses wrong table name. Should query 'orders' not 'customers'.",
        ...     ["Score below threshold"]
        ... )
        >>> print(analysis["category"])
        'intent'
    """
    logger.info("[Query Refiner] Analyzing feedback...")

    # Categorize feedback based on keywords
    feedback_lower = feedback.lower()

    # Syntax issues
    syntax_keywords = ["syntax", "error", "invalid", "malformed", "parse"]
    # Intent issues
    intent_keywords = ["wrong table", "incorrect", "doesn't match", "not answering", "missing data"]
    # Quality issues
    quality_keywords = ["no results", "empty", "null", "formatting", "unreadable"]
    # Completeness issues
    completeness_keywords = ["missing", "incomplete", "lacks", "needs", "should include"]

    category = "unknown"
    if any(kw in feedback_lower for kw in syntax_keywords):
        category = "syntax"
    elif any(kw in feedback_lower for kw in intent_keywords):
        category = "intent"
    elif any(kw in feedback_lower for kw in quality_keywords):
        category = "quality"
    elif any(kw in feedback_lower for kw in completeness_keywords):
        category = "completeness"

    # Extract problems from issues
    problems = issues if issues else ["Score below threshold"]

    # Generate suggestions based on category
    suggestions = []
    if category == "syntax":
        suggestions = [
            "Check table and column names",
            "Verify SQL syntax",
            "Review JOIN conditions"
        ]
    elif category == "intent":
        suggestions = [
            "Verify correct table is being queried",
            "Check if query logic matches user's question",
            "Review WHERE clause filters"
        ]
    elif category == "quality":
        suggestions = [
            "Check if data exists in the table",
            "Review WHERE clause - may be too restrictive",
            "Verify column names in SELECT"
        ]
    elif category == "completeness":
        suggestions = [
            "Add missing columns or filters",
            "Include necessary JOINs",
            "Add aggregations if needed"
        ]

    logger.info(f"[Query Refiner] Feedback category: {category}")

    return {
        "category": category,
        "problems": problems,
        "suggestions": suggestions
    }


# ============================================================================
# Knowledge Base Search
# ============================================================================

async def search_knowledge_base(
    user_query: str,
    limit: int = 3
) -> List[Dict[str, Any]]:
    """
    Search knowledge base for similar successful queries.

    Args:
        user_query: User's natural language query
        limit: Maximum number of results to return

    Returns:
        List of similar queries:
        [
            {
                "query": str,
                "sql": str,
                "score": float,
                "metadata": dict
            }
        ]

    Example:
        >>> results = await search_knowledge_base("Show me all customers", limit=3)
        >>> for result in results:
        ...     print(f"SQL: {result['sql']}")
    """
    logger.info(f"[Query Refiner] Searching KB for similar queries: '{user_query}'")

    try:
        # Import KB manager (local import to avoid circular dependencies)
        from agents.new_sql.kb_manager import search_knowledge_base as kb_search

        # Search for similar queries
        results = await kb_search(
            query=user_query,
            limit=limit,
            filters={"success": True}  # Only successful queries
        )

        logger.info(f"[Query Refiner] Found {len(results)} similar queries")

        return results

    except Exception as e:
        logger.warning(f"[Query Refiner] KB search failed: {e}")
        return []


# ============================================================================
# Query Refinement Strategies
# ============================================================================

def generate_refinement_message(
    original_message: str,
    failed_sql: str,
    feedback: str,
    analysis: Dict[str, Any],
    kb_examples: List[Dict[str, Any]]
) -> str:
    """
    Generate refined message for retry attempt.

    Args:
        original_message: Original user query
        failed_sql: SQL query that failed evaluation
        feedback: Judge's feedback
        analysis: Categorized feedback analysis
        kb_examples: Similar successful queries from KB

    Returns:
        Refined message with guidance for SQL Agent

    Example:
        >>> message = generate_refinement_message(
        ...     "Show me all customers",
        ...     "SELECT * FROM orders",  # Wrong table!
        ...     "Query uses wrong table",
        ...     {"category": "intent", "suggestions": ["Verify correct table"]},
        ...     [{"sql": "SELECT * FROM customers"}]
        ... )
    """
    logger.info("[Query Refiner] Generating refinement message...")

    # Build refinement message
    refinement_parts = [
        f"[RETRY ATTEMPT - Previous query failed evaluation]",
        f"",
        f"Original request: {original_message}",
        f"",
        f"Previous attempt generated:",
        f"```sql",
        f"{failed_sql}",
        f"```",
        f"",
        f"Feedback: {feedback}",
        f"",
        f"Issue category: {analysis['category'].upper()}",
    ]

    # Add suggestions
    if analysis['suggestions']:
        refinement_parts.append("")
        refinement_parts.append("Suggestions for improvement:")
        for suggestion in analysis['suggestions']:
            refinement_parts.append(f"- {suggestion}")

    # Add KB examples if available
    if kb_examples:
        refinement_parts.append("")
        refinement_parts.append("Similar successful queries from knowledge base:")
        for i, example in enumerate(kb_examples[:2], 1):  # Show top 2
            refinement_parts.append(f"")
            refinement_parts.append(f"Example {i}:")
            refinement_parts.append(f"```sql")
            refinement_parts.append(f"{example.get('sql', 'N/A')}")
            refinement_parts.append(f"```")

    # Add specific refinement guidance based on category
    refinement_parts.append("")
    refinement_parts.append("Please generate an improved query that:")

    if analysis['category'] == "syntax":
        refinement_parts.extend([
            "- Uses correct SQL syntax",
            "- Has valid table and column names",
            "- Properly formats JOIN conditions"
        ])
    elif analysis['category'] == "intent":
        refinement_parts.extend([
            "- Queries the correct table(s)",
            "- Matches the user's original question",
            "- Uses appropriate WHERE clause filters"
        ])
    elif analysis['category'] == "quality":
        refinement_parts.extend([
            "- Returns meaningful results",
            "- Doesn't over-filter the data",
            "- Selects relevant columns"
        ])
    elif analysis['category'] == "completeness":
        refinement_parts.extend([
            "- Includes all necessary columns",
            "- Has required JOINs",
            "- Applies needed aggregations"
        ])

    refinement_parts.append("")
    refinement_parts.append(f"Generate the improved SQL query for: {original_message}")

    refined_message = "\n".join(refinement_parts)

    logger.info("[Query Refiner] Refinement message generated")

    return refined_message


# ============================================================================
# Main Refinement Function
# ============================================================================

async def refine_query(
    original_message: str,
    failed_sql: str,
    feedback: str,
    issues: List[str],
    attempt_num: int
) -> str:
    """
    Refine a failed query based on judge feedback and KB examples.

    This is the main entry point for query refinement in the evaluation loop.

    Args:
        original_message: User's original natural language query
        failed_sql: SQL query that failed evaluation
        feedback: Judge's evaluation feedback
        issues: List of identified issues
        attempt_num: Current attempt number (for logging)

    Returns:
        Refined message to pass to SQL Agent for retry

    Example:
        >>> refined = await refine_query(
        ...     "Show me all customers",
        ...     "SELECT * FROM orders",
        ...     "Query uses wrong table",
        ...     ["Score below threshold"],
        ...     2
        ... )
        >>> print("Refined:" in refined)
        True
    """
    logger.info(f"[Query Refiner] Refining query for attempt {attempt_num}...")
    logger.info(f"[Query Refiner] Original message: {original_message}")
    logger.info(f"[Query Refiner] Failed SQL: {failed_sql[:100]}...")

    try:
        # Step 1: Analyze feedback
        analysis = analyze_feedback(feedback, issues)
        logger.info(f"[Query Refiner] Analysis category: {analysis['category']}")

        # Step 2: Search knowledge base for similar queries
        kb_examples = await search_knowledge_base(original_message, limit=3)
        logger.info(f"[Query Refiner] Found {len(kb_examples)} KB examples")

        # Step 3: Generate refinement message
        refined_message = generate_refinement_message(
            original_message=original_message,
            failed_sql=failed_sql,
            feedback=feedback,
            analysis=analysis,
            kb_examples=kb_examples
        )

        logger.info("[Query Refiner] Query refinement complete")

        return refined_message

    except Exception as e:
        logger.error(f"[Query Refiner] Refinement failed: {e}", exc_info=True)

        # Fallback: Return original message with basic feedback
        fallback_message = f"""
[RETRY ATTEMPT {attempt_num}]

Original request: {original_message}

Previous attempt failed with feedback:
{feedback}

Please generate an improved SQL query that addresses this feedback.
"""
        return fallback_message


# ============================================================================
# Test Function
# ============================================================================

async def test_query_refiner():
    """Test the query refiner"""
    print("\n" + "="*80)
    print("TESTING QUERY REFINER")
    print("="*80)

    test_cases = [
        {
            "name": "Wrong Table - Intent Issue",
            "original_message": "Show me all customers from USA",
            "failed_sql": "SELECT * FROM orders WHERE country = 'USA'",
            "feedback": "Query uses wrong table. Should query 'customers' not 'orders'.",
            "issues": ["Intent mismatch"],
            "expected_category": "intent"
        },
        {
            "name": "Syntax Error",
            "original_message": "Count total sales",
            "failed_sql": "SELECT COUNT(*) FORM sales",  # FORM instead of FROM
            "feedback": "SQL syntax error: 'FORM' is not valid, should be 'FROM'",
            "issues": ["Syntax error"],
            "expected_category": "syntax"
        },
        {
            "name": "No Results - Quality Issue",
            "original_message": "Show me recent orders",
            "failed_sql": "SELECT * FROM orders WHERE date > '2099-01-01'",  # Future date
            "feedback": "Query returns no results. Date filter may be incorrect.",
            "issues": ["No results returned"],
            "expected_category": "quality"
        }
    ]

    results = []

    for i, test in enumerate(test_cases, 1):
        print(f"\n[Test {i}] {test['name']}")
        print(f"  Original: {test['original_message']}")
        print(f"  Failed SQL: {test['failed_sql']}")

        try:
            # Test feedback analysis
            analysis = analyze_feedback(test['feedback'], test['issues'])
            category_correct = (analysis['category'] == test['expected_category'])

            status = "[OK]" if category_correct else "[FAIL]"
            print(f"  {status} Category: {analysis['category']} (expected: {test['expected_category']})")
            print(f"  Suggestions: {', '.join(analysis['suggestions'][:2])}...")

            # Test refinement
            refined = await refine_query(
                original_message=test['original_message'],
                failed_sql=test['failed_sql'],
                feedback=test['feedback'],
                issues=test['issues'],
                attempt_num=2
            )

            has_feedback = test['feedback'] in refined
            has_original = test['original_message'] in refined
            refinement_ok = has_feedback and has_original

            status = "[OK]" if refinement_ok else "[FAIL]"
            print(f"  {status} Refinement message: {len(refined)} chars")

            results.append({
                "test": test['name'],
                "category_correct": category_correct,
                "refinement_ok": refinement_ok
            })

        except Exception as e:
            print(f"  [FAIL] Error: {e}")
            import traceback
            traceback.print_exc()
            results.append({
                "test": test['name'],
                "category_correct": False,
                "refinement_ok": False
            })

    # Summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)

    category_passed = sum(1 for r in results if r['category_correct'])
    refinement_passed = sum(1 for r in results if r['refinement_ok'])
    total = len(results)

    print(f"\nCategory Detection: {category_passed}/{total} ({100*category_passed/total:.0f}%)")
    print(f"Refinement Generation: {refinement_passed}/{total} ({100*refinement_passed/total:.0f}%)")

    for result in results:
        cat_status = "[OK]" if result['category_correct'] else "[FAIL]"
        ref_status = "[OK]" if result['refinement_ok'] else "[FAIL]"
        print(f"  {result['test']}: Category {cat_status}, Refinement {ref_status}")

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test the query refiner"""
    import asyncio

    asyncio.run(test_query_refiner())
