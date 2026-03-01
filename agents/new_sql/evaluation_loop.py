"""
Evaluation Loop - Iterative Query Refinement

This module implements the evaluation loop that:
1. Generates SQL query
2. Evaluates with Judge Agent
3. Refines if score < 7
4. Repeats up to 3 times
5. Returns best result

Phase 3: OUTPUT Flow Enhancement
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
# Evaluation Loop
# ============================================================================

async def evaluate_with_retry(
    message: str,
    access_token: str,
    session_id: str,
    dataset: Optional[Dict] = None,
    max_attempts: int = 5,
    confidence_threshold: float = 7.0
) -> Dict[str, Any]:
    """
    Execute SQL query with iterative evaluation and refinement.

    Flow:
    1. Generate SQL query (Attempt 1)
    2. Execute query
    3. Evaluate with Judge Agent
    4. If score < threshold and attempts < max:
       - Analyze feedback
       - Refine query (using feedback + RAG)
       - Retry (Attempt 2, 3...)
    5. Return best result

    Args:
        message: User's natural language query
        access_token: User's authentication token
        session_id: Session ID for context
        dataset: Dataset configuration (optional)
        max_attempts: Maximum retry attempts (default: 5)
        confidence_threshold: Minimum score to accept (default: 7.0)

    Returns:
        Dict with evaluation result:
        {
            "status": "success" | "error",
            "response": str (formatted response for user),
            "sql_query": str,
            "score": float,
            "attempts": int,
            "history": List[Dict] (attempt history)
        }

    Example:
        >>> result = await evaluate_with_retry(
        ...     message="Show me all customers",
        ...     access_token="token",
        ...     session_id="session"
        ... )
        >>> print(result["score"])
        8.5
    """
    logger.info(f"[Evaluation Loop] Starting evaluation with max {max_attempts} attempts")
    logger.info(f"[Evaluation Loop] Confidence threshold: {confidence_threshold}")

    # Import locally to avoid circular dependencies
    from agents.new_sql.judge_agent import evaluate_query
    from agents.new_sql.query_refiner import refine_query
    from agents.new_sql.kb_manager import save_query_to_kb
    from agents.new_sql.rag_enhancer import enhance_query_with_rag

    # Track attempt history
    attempts_history = []
    best_result = None
    best_score = 0.0

    # Track previous attempt for refinement
    previous_sql = None
    previous_feedback = None
    previous_issues = []

    for attempt_num in range(1, max_attempts + 1):
        logger.info(f"[Evaluation Loop] Attempt {attempt_num}/{max_attempts}")

        try:
            # ================================================================
            # STEP 1: Generate SQL Query
            # ================================================================
            logger.info(f"[Evaluation Loop] [Attempt {attempt_num}] Generating SQL query...")

            # For first attempt, enhance with RAG context from knowledge base
            # For retries, enhance with feedback from previous attempt
            if attempt_num == 1:
                logger.info(f"[Evaluation Loop] [Attempt {attempt_num}] Enhancing query with RAG context...")
                query_message = await enhance_query_with_rag(message, enable_rag=True)
            else:
                # Use query refiner to generate improved query based on feedback
                logger.info(f"[Evaluation Loop] [Attempt {attempt_num}] Refining query based on previous feedback...")
                query_message = await refine_query(
                    original_message=message,
                    failed_sql=previous_sql or "N/A",
                    feedback=previous_feedback or "No feedback available",
                    issues=previous_issues,
                    attempt_num=attempt_num
                )
                logger.info(f"[Evaluation Loop] [Attempt {attempt_num}] Using refined query message")

            # Create SQL Agent and generate query
            from agents.sql.sql_agent import create_sql_agent_with_access_token

            sql_agent = create_sql_agent_with_access_token(
                dataset=dataset,
                access_token=access_token,
                session_id=session_id
            )

            agent_response = await sql_agent.arun(query_message)

            # Extract response
            if hasattr(agent_response, 'content'):
                response_content = agent_response.content
            else:
                response_content = str(agent_response)

            logger.info(f"[Evaluation Loop] [Attempt {attempt_num}] SQL Agent completed")

            # ================================================================
            # STEP 2: Evaluate Query with Judge Agent
            # ================================================================
            logger.info(f"[Evaluation Loop] [Attempt {attempt_num}] Evaluating with Judge Agent...")

            # For evaluation, we need to extract the SQL query from the response
            # The SQL Agent response typically contains the SQL in markdown format
            sql_query = extract_sql_from_response(response_content)

            if not sql_query:
                logger.warning(f"[Evaluation Loop] [Attempt {attempt_num}] Could not extract SQL from response")
                sql_query = "N/A"

            # Evaluate the query
            evaluation = await evaluate_query(
                user_query=message,
                generated_sql=sql_query,
                query_result=response_content,
                schema_context=None  # TODO: Add schema context
            )

            score = evaluation['score']
            accept = evaluation['accept']
            feedback = evaluation['feedback']

            logger.info(f"[Evaluation Loop] [Attempt {attempt_num}] Score: {score}/10, Accept: {accept}")

            # ================================================================
            # STEP 3: Record Attempt
            # ================================================================
            attempt_record = {
                "attempt": attempt_num,
                "sql_query": sql_query,
                "response": response_content,
                "score": score,
                "accept": accept,
                "feedback": feedback,
                "issues": evaluation.get('issues', []),
                "suggestions": evaluation.get('suggestions', [])
            }

            attempts_history.append(attempt_record)

            # Track best result
            if score > best_score:
                best_score = score
                best_result = attempt_record

            # Track previous attempt for refinement in next retry
            previous_sql = sql_query
            previous_feedback = feedback
            previous_issues = evaluation.get('issues', [])

            # ================================================================
            # STEP 4: Decide Accept or Retry
            # ================================================================
            if accept or score >= confidence_threshold:
                logger.info(f"[Evaluation Loop] [Attempt {attempt_num}] Query accepted (score: {score})")

                # Save to knowledge base
                try:
                    await save_query_to_kb(
                        user_query=message,
                        generated_sql=sql_query,
                        result_summary=response_content[:500] if response_content else "No result",
                        confidence_score=score,
                        success=True,
                        attempt_count=attempt_num,
                        user_id=access_token[:20] if access_token else None,  # Use token prefix as user ID
                        session_id=session_id,
                        metadata={
                            "evaluation": {
                                "feedback": feedback[:200] if feedback else None,
                                "issues": evaluation.get('issues', []),
                                "suggestions": evaluation.get('suggestions', [])
                            },
                            "dataset": dataset.get("name") if dataset else None
                        }
                    )
                    logger.info("[Evaluation Loop] Query saved to knowledge base")
                except Exception as kb_error:
                    # Non-blocking - log error but continue
                    logger.warning(f"[Evaluation Loop] Failed to save to KB (non-blocking): {kb_error}")

                return {
                    "status": "success",
                    "response": response_content,
                    "sql_query": sql_query,
                    "score": score,
                    "attempts": attempt_num,
                    "history": attempts_history,
                    "evaluation": evaluation
                }

            else:
                logger.info(f"[Evaluation Loop] [Attempt {attempt_num}] Query rejected (score: {score} < {confidence_threshold})")

                if attempt_num < max_attempts:
                    logger.info(f"[Evaluation Loop] [Attempt {attempt_num}] Will retry with refinement...")
                    # Continue to next attempt
                else:
                    logger.warning(f"[Evaluation Loop] Max attempts reached, returning best result (score: {best_score})")

        except Exception as e:
            logger.error(f"[Evaluation Loop] [Attempt {attempt_num}] Error: {e}", exc_info=True)

            # Record failed attempt
            attempts_history.append({
                "attempt": attempt_num,
                "sql_query": None,
                "response": None,
                "score": 0.0,
                "accept": False,
                "feedback": f"Error: {str(e)}",
                "issues": [str(e)],
                "suggestions": []
            })

            if attempt_num < max_attempts:
                logger.info(f"[Evaluation Loop] [Attempt {attempt_num}] Error occurred, will retry...")
                continue
            else:
                logger.error(f"[Evaluation Loop] Max attempts reached with errors")

    # ========================================================================
    # STEP 5: Return Best Result
    # ========================================================================
    if best_result:
        logger.info(f"[Evaluation Loop] Returning best result from {len(attempts_history)} attempts")
        logger.info(f"[Evaluation Loop] Best score: {best_score}/10")

        return {
            "status": "partial_success",
            "response": best_result['response'],
            "sql_query": best_result['sql_query'],
            "score": best_score,
            "attempts": len(attempts_history),
            "history": attempts_history,
            "message": f"Query completed with score {best_score}/10 after {len(attempts_history)} attempts"
        }
    else:
        logger.error(f"[Evaluation Loop] All attempts failed")

        return {
            "status": "error",
            "response": "Failed to generate acceptable query after multiple attempts. Please try rephrasing your question.",
            "sql_query": None,
            "score": 0.0,
            "attempts": len(attempts_history),
            "history": attempts_history,
            "message": "All evaluation attempts failed"
        }


# ============================================================================
# Helper Functions
# ============================================================================

def extract_sql_from_response(response: str) -> Optional[str]:
    """
    Extract SQL query from agent response.

    The SQL Agent typically returns SQL in markdown code blocks.

    Args:
        response: Agent response text

    Returns:
        Extracted SQL query or None

    Example:
        >>> response = "Here's the query:\\n```sql\\nSELECT * FROM users\\n```"
        >>> sql = extract_sql_from_response(response)
        >>> print(sql)
        'SELECT * FROM users'
    """
    import re

    # Try to find SQL in markdown code block
    sql_pattern = r'```sql\n(.*?)\n```'
    match = re.search(sql_pattern, response, re.DOTALL)

    if match:
        return match.group(1).strip()

    # Try to find SQL without markdown
    # Look for SELECT, INSERT, UPDATE, DELETE keywords
    sql_keywords = ['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'WITH']

    for keyword in sql_keywords:
        if keyword in response.upper():
            # Try to extract from keyword to semicolon or end
            pattern = rf'({keyword}[^;]*(?:;|$))'
            match = re.search(pattern, response, re.IGNORECASE | re.DOTALL)
            if match:
                return match.group(1).strip()

    return None


# ============================================================================
# Test Function
# ============================================================================

async def test_evaluation_loop():
    """Test the evaluation loop"""
    print("\n" + "="*80)
    print("TESTING EVALUATION LOOP")
    print("="*80)

    print("\nNote: This test requires a running database and valid credentials.")
    print("For now, testing the loop structure without actual SQL execution.\n")

    # Test extract_sql_from_response
    print("[Test 1] SQL Extraction")

    test_responses = [
        ("```sql\nSELECT * FROM users\n```", "SELECT * FROM users"),
        ("The query is: SELECT * FROM orders;", "SELECT * FROM orders;"),
        ("Here's what I found: SELECT name FROM customers", "SELECT name FROM customers")
    ]

    for response, expected in test_responses:
        extracted = extract_sql_from_response(response)
        status = "[OK]" if extracted and expected in extracted else "[FAIL]"
        print(f"  {status} Extracted: {extracted}")

    print("\n" + "="*80)
    print("EVALUATION LOOP STRUCTURE TEST COMPLETE")
    print("="*80 + "\n")

    print("To test with real queries, run:")
    print("  python agents/new_sql/test_phase3_integration.py")


if __name__ == "__main__":
    """Test the evaluation loop"""
    import asyncio

    asyncio.run(test_evaluation_loop())
