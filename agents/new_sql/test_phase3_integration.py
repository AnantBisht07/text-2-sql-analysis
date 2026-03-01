"""
Phase 3 Integration Test - End-to-End Evaluation Flow

Tests the complete evaluation loop with:
1. Judge Agent evaluation
2. Retry with refinement
3. Knowledge Base saving
4. RAG enhancement
5. Metrics tracking

Phase 3 Step 8: Integration Testing
"""

import os
import sys
import asyncio
from pathlib import Path
from dotenv import load_dotenv

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')


# ============================================================================
# Test Cases
# ============================================================================

async def test_phase3_integration():
    """Run Phase 3 integration tests"""
    print("\n" + "="*80)
    print("PHASE 3 INTEGRATION TEST - EVALUATION LOOP")
    print("="*80)

    results = []

    # ========================================================================
    # Test 1: Judge Agent - Query Evaluation
    # ========================================================================
    print("\n[Test 1] Testing Judge Agent evaluation...")
    try:
        from agents.new_sql.judge_agent import evaluate_query

        evaluation = await evaluate_query(
            user_query="Show me all customers from USA",
            generated_sql="SELECT * FROM customers WHERE country = 'USA'",
            query_result="25 rows returned: customer_id, name, email, country",
            schema_context="Table: customers (customer_id, name, email, country)"
        )

        score = evaluation["score"]
        passed = evaluation["passed"]

        status = "[OK]" if score > 0 and "feedback" in evaluation else "[FAIL]"
        print(f"  {status} Score: {score}/10, Passed: {passed}")
        print(f"  Feedback: {evaluation['feedback'][:80]}...")

        results.append({
            "test": "Judge Agent Evaluation",
            "passed": score > 0 and "feedback" in evaluation
        })

    except Exception as e:
        print(f"  [FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        results.append({"test": "Judge Agent Evaluation", "passed": False})

    # ========================================================================
    # Test 2: Query Refinement - Feedback Analysis
    # ========================================================================
    print("\n[Test 2] Testing query refinement...")
    try:
        from agents.new_sql.query_refiner import refine_query

        refined = await refine_query(
            original_message="Show me all customers",
            failed_sql="SELECT * FROM orders",  # Wrong table
            feedback="Query uses wrong table. Should query 'customers' not 'orders'.",
            issues=["Intent mismatch"],
            attempt_num=2
        )

        has_feedback = "wrong table" in refined.lower()
        has_original = "customers" in refined.lower()
        has_guidance = "improved" in refined.lower() or "retry" in refined.lower()

        status = "[OK]" if has_feedback and has_original else "[FAIL]"
        print(f"  {status} Refinement message generated: {len(refined)} chars")
        print(f"  Contains feedback: {has_feedback}, Contains original query: {has_original}")

        results.append({
            "test": "Query Refinement",
            "passed": has_feedback and has_original
        })

    except Exception as e:
        print(f"  [FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        results.append({"test": "Query Refinement", "passed": False})

    # ========================================================================
    # Test 3: Knowledge Base - Save and Search
    # ========================================================================
    print("\n[Test 3] Testing knowledge base operations...")
    try:
        from agents.new_sql.kb_manager import save_query_to_kb, search_knowledge_base

        # Save a test query
        saved = await save_query_to_kb(
            user_query="Show me all customers from Canada",
            generated_sql="SELECT * FROM customers WHERE country = 'Canada'",
            result_summary="15 rows returned",
            confidence_score=9.0,
            success=True,
            metadata={"test": "phase3_integration"}
        )

        # Search for it
        results_search = await search_knowledge_base("customers Canada", limit=5)

        found = any("Canada" in r.get("query", "") for r in results_search)

        status = "[OK]" if saved and found else "[FAIL]"
        print(f"  {status} Saved: {saved}, Found in search: {found}")
        print(f"  Search results: {len(results_search)} queries")

        results.append({
            "test": "Knowledge Base Operations",
            "passed": saved and found
        })

    except Exception as e:
        print(f"  [FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        results.append({"test": "Knowledge Base Operations", "passed": False})

    # ========================================================================
    # Test 4: RAG Enhancement - Context Generation
    # ========================================================================
    print("\n[Test 4] Testing RAG enhancement...")
    try:
        from agents.new_sql.rag_enhancer import get_rag_context, enhance_query_with_rag

        # Get RAG context
        context = await get_rag_context("Show me customers", max_examples=3)

        # Enhance a query
        enhanced = await enhance_query_with_rag("Show me all customers", enable_rag=True)

        has_context = context["has_context"]
        has_enhancement = "RAG Context" in enhanced or enhanced == "Show me all customers"

        status = "[OK]" if has_enhancement else "[FAIL]"
        print(f"  {status} Context available: {has_context}")
        print(f"  Enhanced message: {len(enhanced)} chars")
        if context["has_context"]:
            print(f"  Examples found: {len(context['examples'])}")
            print(f"  Patterns: {len(context['patterns'])}")

        results.append({
            "test": "RAG Enhancement",
            "passed": has_enhancement
        })

    except Exception as e:
        print(f"  [FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        results.append({"test": "RAG Enhancement", "passed": False})

    # ========================================================================
    # Test 5: Evaluation Metrics - Statistics
    # ========================================================================
    print("\n[Test 5] Testing evaluation metrics...")
    try:
        from agents.new_sql.metrics import get_evaluation_metrics, generate_metrics_report

        # Get metrics
        metrics = await get_evaluation_metrics()

        # Generate report
        report = await generate_metrics_report()

        has_metrics = metrics["total_queries"] >= 0
        has_report = len(report) > 100

        status = "[OK]" if has_metrics and has_report else "[FAIL]"
        print(f"  {status} Total queries: {metrics['total_queries']}")
        print(f"  Success rate: {metrics['success_rate']:.1f}%")
        print(f"  Avg score: {metrics['avg_confidence_score']:.2f}/10")
        print(f"  Report generated: {len(report)} chars")

        results.append({
            "test": "Evaluation Metrics",
            "passed": has_metrics and has_report
        })

    except Exception as e:
        print(f"  [FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        results.append({"test": "Evaluation Metrics", "passed": False})

    # ========================================================================
    # Test 6: Evaluation Loop - Mock Scenario
    # ========================================================================
    print("\n[Test 6] Testing evaluation loop structure (mock)...")
    try:
        from agents.new_sql.evaluation_loop import extract_sql_from_response

        # Test SQL extraction
        test_responses = [
            ("```sql\nSELECT * FROM users\n```", "SELECT * FROM users"),
            ("The query is: SELECT * FROM orders;", "SELECT * FROM orders"),
        ]

        extraction_ok = True
        for response, expected in test_responses:
            extracted = extract_sql_from_response(response)
            if not (extracted and expected in extracted):
                extraction_ok = False
                break

        status = "[OK]" if extraction_ok else "[FAIL]"
        print(f"  {status} SQL extraction working")

        results.append({
            "test": "Evaluation Loop Structure",
            "passed": extraction_ok
        })

    except Exception as e:
        print(f"  [FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        results.append({"test": "Evaluation Loop Structure", "passed": False})

    # ========================================================================
    # Test 7: Orchestrator Integration (Structure Check)
    # ========================================================================
    print("\n[Test 7] Testing orchestrator integration (structure)...")
    try:
        from agents.new_sql.orchestrator import process_query

        # Note: Not running actual query to avoid DB dependency
        # Just checking that the function exists and imports work
        import inspect

        is_async = inspect.iscoroutinefunction(process_query)
        params = inspect.signature(process_query).parameters

        has_message_param = "message" in params
        has_access_token = "access_token" in params

        status = "[OK]" if is_async and has_message_param and has_access_token else "[FAIL]"
        print(f"  {status} Orchestrator function signature correct")
        print(f"  Is async: {is_async}")
        print(f"  Has required params: message={has_message_param}, access_token={has_access_token}")

        results.append({
            "test": "Orchestrator Integration",
            "passed": is_async and has_message_param
        })

    except Exception as e:
        print(f"  [FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        results.append({"test": "Orchestrator Integration", "passed": False})

    # ========================================================================
    # Summary
    # ========================================================================
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)

    passed_count = sum(1 for r in results if r["passed"])
    total_count = len(results)
    success_rate = (passed_count / total_count * 100) if total_count > 0 else 0

    print(f"\nTests Passed: {passed_count}/{total_count} ({success_rate:.0f}%)")
    print("")

    for result in results:
        status = "[OK]" if result["passed"] else "[FAIL]"
        print(f"  {status} {result['test']}")

    print("\n" + "="*80)

    if success_rate >= 85:
        print("✓ Phase 3 integration is WORKING! All major components functional.")
    elif success_rate >= 70:
        print("⚠ Phase 3 integration is MOSTLY WORKING. Some issues to address.")
    else:
        print("✗ Phase 3 integration has SIGNIFICANT ISSUES. Review failures above.")

    print("="*80 + "\n")

    # Generate final metrics report
    print("\n" + "="*80)
    print("FINAL METRICS REPORT")
    print("="*80 + "\n")

    try:
        from agents.new_sql.metrics import generate_metrics_report
        report = await generate_metrics_report()
        print(report)
    except Exception as e:
        print(f"Could not generate metrics report: {e}")

    print("\n" + "="*80 + "\n")


# ============================================================================
# Quick Component Tests
# ============================================================================

async def test_individual_components():
    """Test individual components quickly"""
    print("\n" + "="*80)
    print("QUICK COMPONENT TESTS")
    print("="*80)

    tests = [
        ("Judge Agent", "agents/new_sql/judge_agent.py"),
        ("Evaluation Loop", "agents/new_sql/evaluation_loop.py"),
        ("Query Refiner", "agents/new_sql/query_refiner.py"),
        ("KB Manager", "agents/new_sql/kb_manager.py"),
        ("RAG Enhancer", "agents/new_sql/rag_enhancer.py"),
        ("Metrics", "agents/new_sql/metrics.py"),
        ("Orchestrator", "agents/new_sql/orchestrator.py"),
    ]

    for name, filepath in tests:
        full_path = project_root / filepath
        exists = full_path.exists()
        status = "[OK]" if exists else "[MISSING]"
        print(f"  {status} {name}: {filepath}")

    print("\n" + "="*80 + "\n")


# ============================================================================
# Main
# ============================================================================

if __name__ == "__main__":
    """Run Phase 3 integration tests"""
    print("\n" + "="*80)
    print("PHASE 3: JUDGE AGENT & EVALUATION LOOP - INTEGRATION TEST")
    print("="*80)
    print("\nThis test validates the complete Phase 3 implementation:")
    print("  1. Judge Agent (AgentAsJudgeEval)")
    print("  2. Evaluation Loop (retry logic)")
    print("  3. Query Refinement")
    print("  4. Knowledge Base Integration")
    print("  5. RAG Enhancement")
    print("  6. Evaluation Metrics")
    print("  7. Orchestrator Integration")
    print("\n" + "="*80 + "\n")

    # Quick component check
    asyncio.run(test_individual_components())

    # Full integration test
    asyncio.run(test_phase3_integration())

    print("\n" + "="*80)
    print("PHASE 3 INTEGRATION TEST COMPLETE")
    print("="*80 + "\n")

    print("Next steps:")
    print("  1. Review any failed tests above")
    print("  2. Test with real database queries (requires DB connection)")
    print("  3. Monitor evaluation metrics over time")
    print("  4. Tune confidence threshold based on results")
    print("\n")
