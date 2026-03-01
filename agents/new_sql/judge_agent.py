"""
Judge Agent - SQL Query Evaluation

This agent evaluates the quality of generated SQL queries and their results
using Agno's AgentAsJudgeEval framework.

Phase 3: OUTPUT Flow Enhancement
"""

import os
import sys
from typing import Dict, Any, Optional
from pathlib import Path
from dotenv import load_dotenv
from agno.agent import Agent
from agno.models.openrouter import OpenRouter
from agno.db.sqlite import SqliteDb
from agno.eval.agent_as_judge import AgentAsJudgeEval
from agno.utils.log import logger

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')


# ============================================================================
# Database Setup for Evaluations (SQLite)
# ============================================================================

def get_eval_database() -> SqliteDb:
    """
    Get SQLite database for storing AgentAsJudgeEval evaluations.

    Note: Using SQLite instead of Doltgres because Agno's PostgresDb uses
    complex introspection queries that aren't compatible with Doltgres.
    SQLite is lightweight and perfect for evaluation tracking.

    Returns:
        SqliteDb: Database instance for evaluation results

    Example:
        >>> db = get_eval_database()
        >>> # Evaluations will be persisted in SQLite
    """
    # Create data directory if needed
    data_dir = project_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    db_path = data_dir / "evaluations.db"

    db = SqliteDb(db_file=str(db_path))
    logger.info(f"Evaluation database: SQLite at {db_path}")

    return db


# ============================================================================
# Judge Agent Creation (Using Agno's AgentAsJudgeEval)
# ============================================================================

def create_judge_evaluator() -> AgentAsJudgeEval:
    """
    Create Agno AgentAsJudgeEval for SQL query evaluation.

    Returns:
        AgentAsJudgeEval: Configured evaluator with criteria and scoring

    Example:
        >>> evaluator = create_judge_evaluator()
        >>> result = evaluator.run(input="query", output="result")
        >>> print(result.score)
    """
    # Get model from environment
    model_id = os.getenv("JUDGE_AGENT_MODEL", "deepseek/deepseek-chat")
    threshold = float(os.getenv("JUDGE_CONFIDENCE_THRESHOLD", "7.0"))

    # Create evaluator agent
    evaluator_agent = Agent(
        name="sql-query-judge",
        model=OpenRouter(
            id=model_id,
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY")
        ),
        description="Expert SQL query evaluator",
        instructions="""You are an expert SQL query evaluator. Evaluate queries based on:
1. Syntax correctness (30%): Valid SQL, proper structure
2. Intent matching (40%): Answers user's question accurately
3. Result quality (20%): Meaningful, well-formatted results
4. Completeness (10%): All filters applied, optimized

Be objective and constructive in your evaluation.""",
        markdown=False
    )

    # Get database for storing evaluations
    db = get_eval_database()

    # Create AgentAsJudgeEval
    evaluation_criteria = """
Evaluate the SQL query and its results based on these criteria:

**Syntax & Correctness (30%)**: Is the SQL syntactically correct? Are table/column names valid? Are JOINs proper?

**Intent Matching (40%)**: Does the query answer the user's question? Are all requested fields included? Is the logic correct?

**Result Quality (20%)**: Are results meaningful and relevant? Is data formatted properly? Any obvious errors?

**Completeness (10%)**: Are all necessary filters applied? Is the query optimized? Are aggregations correct?

SCORING GUIDELINES:
- 9-10: Excellent query, perfect match, no issues
- 7-8: Good query, minor improvements possible
- 5-6: Acceptable query, needs refinement
- 3-4: Poor query, significant issues
- 1-2: Failed query, completely wrong

Provide a score from 1-10.
"""

    evaluator = AgentAsJudgeEval(
        name="SQL Query Evaluation",
        criteria=evaluation_criteria,
        evaluator_agent=evaluator_agent,
        scoring_strategy="numeric",  # Score 1-10
        threshold=threshold,  # Pass if score >= threshold
        db=db
    )

    logger.info(f"AgentAsJudgeEval created with threshold: {threshold}")

    return evaluator


# ============================================================================
# Query Evaluation (Using AgentAsJudgeEval)
# ============================================================================

async def evaluate_query(
    user_query: str,
    generated_sql: str,
    query_result: str,
    schema_context: Optional[str] = None
) -> Dict[str, Any]:
    """
    Evaluate a SQL query and its results using AgentAsJudgeEval.

    Args:
        user_query: Original user question in natural language
        generated_sql: Generated SQL query
        query_result: Query execution results
        schema_context: Optional schema information

    Returns:
        Dict with evaluation result:
        {
            "score": int (1-10),
            "passed": bool,
            "feedback": str,
            "accept": bool (alias for passed)
        }

    Example:
        >>> result = await evaluate_query(
        ...     "Show me all customers",
        ...     "SELECT * FROM customers",
        ...     "10 rows returned"
        ... )
        >>> print(result["score"])
        8
    """
    logger.info("[Judge Agent] Evaluating query with AgentAsJudgeEval...")

    try:
        # Create evaluator
        evaluator = create_judge_evaluator()

        # Build input (user's question + context)
        eval_input = f"""User's Question: {user_query}

Generated SQL:
```sql
{generated_sql}
```
"""

        if schema_context:
            eval_input += f"\nAvailable Schema:\n{schema_context[:300]}..."

        # Build output (query result to evaluate)
        eval_output = f"""Query Result:
{query_result[:500]}...
"""

        # Run evaluation
        logger.info("[Judge Agent] Running AgentAsJudgeEval.run()...")

        # AgentAsJudgeEval.run() returns an evaluation result object
        evaluation_result = evaluator.run(
            input=eval_input,
            output=eval_output,
            print_results=False  # Don't print to console
        )

        # Extract the actual result from the results list
        # AgentAsJudgeResult contains a list of individual evaluation results
        if hasattr(evaluation_result, 'results') and len(evaluation_result.results) > 0:
            individual_result = evaluation_result.results[0]
            logger.info(f"[Judge Agent] Individual result type: {type(individual_result)}")
            logger.info(f"[Judge Agent] Individual result attributes: {dir(individual_result)}")

            # Check what's actually in the object
            if hasattr(individual_result, '__dict__'):
                logger.info(f"[Judge Agent] Individual result __dict__: {individual_result.__dict__}")

            # Extract score and passed from the individual result
            score = individual_result.score if hasattr(individual_result, 'score') else 5
            passed = individual_result.passed if hasattr(individual_result, 'passed') else False

            logger.info(f"[Judge Agent] Has score attr: {hasattr(individual_result, 'score')}")
            logger.info(f"[Judge Agent] Has passed attr: {hasattr(individual_result, 'passed')}")

            # Get feedback (explanation from judge)
            feedback = ""
            if hasattr(individual_result, 'explanation'):
                feedback = individual_result.explanation
            elif hasattr(individual_result, 'feedback'):
                feedback = individual_result.feedback
            elif hasattr(individual_result, 'response'):
                feedback = str(individual_result.response)
            else:
                feedback = f"Evaluation complete. Score: {score}/10"
        else:
            # Fallback if no results found
            logger.warning("[Judge Agent] No results in evaluation_result.results")
            score = 5
            passed = False
            feedback = "No evaluation results returned"

        logger.info(f"[Judge Agent] Score: {score}/10, Passed: {passed}")

        # Return in format compatible with evaluation_loop
        return {
            "score": score,
            "passed": passed,
            "accept": passed,  # Alias for passed
            "feedback": feedback,
            "issues": [] if passed else ["Score below threshold"],
            "suggestions": [],
            "confidence": 0.9 if passed else 0.6
        }

    except Exception as e:
        logger.error(f"[Judge Agent] Evaluation error: {e}", exc_info=True)

        # Return default evaluation on error
        return {
            "score": 5,
            "passed": False,
            "accept": False,
            "feedback": f"Evaluation failed: {str(e)}",
            "issues": [str(e)],
            "suggestions": [],
            "confidence": 0.5
        }


# ============================================================================
# Test Function
# ============================================================================

async def test_judge_agent():
    """Test the judge agent with AgentAsJudgeEval"""
    print("\n" + "="*80)
    print("TESTING JUDGE AGENT (AgentAsJudgeEval)")
    print("="*80)

    test_cases = [
        {
            "name": "Excellent Query",
            "user_query": "Show me all customers from USA",
            "generated_sql": "SELECT * FROM customers WHERE country = 'USA'",
            "query_result": "10 rows returned: customer_id, name, email, country",
            "expected_pass": True
        },
        {
            "name": "Poor Query - Wrong Table",
            "user_query": "Show me all orders",
            "generated_sql": "SELECT * FROM customers",  # Wrong table!
            "query_result": "10 rows returned but from customers, not orders",
            "expected_pass": False
        }
    ]

    results = []

    for i, test in enumerate(test_cases, 1):
        print(f"\n[Test {i}] {test['name']}")
        print(f"  User Query: {test['user_query']}")
        print(f"  SQL: {test['generated_sql']}")

        try:
            evaluation = await evaluate_query(
                user_query=test['user_query'],
                generated_sql=test['generated_sql'],
                query_result=test['query_result']
            )

            score = evaluation['score']
            passed = evaluation['passed']
            feedback = evaluation['feedback']

            expected_pass = test['expected_pass']
            correct = (passed == expected_pass)

            status = "[OK]" if correct else "[FAIL]"

            print(f"  {status} Score: {score}/10, Passed: {passed} (expected: {expected_pass})")
            print(f"  Feedback: {feedback[:80]}...")

            results.append({
                "test": test['name'],
                "score": score,
                "correct": correct,
                "passed": passed
            })

        except Exception as e:
            print(f"  [FAIL] Error: {e}")
            import traceback
            traceback.print_exc()
            results.append({
                "test": test['name'],
                "score": 0,
                "correct": False,
                "passed": False
            })

    # Summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)

    passed = sum(1 for r in results if r['correct'])
    total = len(results)

    print(f"\nTests Passed: {passed}/{total} ({100*passed/total:.0f}%)")

    for result in results:
        status = "[OK]" if result['correct'] else "[FAIL]"
        print(f"  {status} {result['test']}: Score {result['score']}/10, Passed: {result['passed']}")

    print("\n" + "="*80)
    print("NOTE: Evaluations are stored in Doltgres (ai schema)")
    print("="*80 + "\n")


if __name__ == "__main__":
    """Test the judge agent"""
    import asyncio

    asyncio.run(test_judge_agent())
