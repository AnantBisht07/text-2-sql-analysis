"""
Schema Evaluation Loop - Iterative Schema Quality Improvement

This module orchestrates the schema evaluation and refinement process:
1. Generate initial schema from CSV
2. Evaluate schema quality with Schema Judge
3. If score < threshold, refine and retry (up to max attempts)
4. Return validated schema

Parallel to evaluation_loop.py for OUTPUT flow.

Phase 2: INJECTION Flow Enhancement - Schema Evaluation Orchestration
"""

import os
import sys
from typing import Dict, Any, Optional
from pathlib import Path
from dotenv import load_dotenv
from agno.utils.log import logger

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')


# ============================================================================
# Schema Evaluation Loop
# ============================================================================

async def evaluate_schema_with_retry(
    file_path: str,
    table_name: Optional[str] = None,
    schema_name: str = "public",
    max_attempts: int = 3,
    confidence_threshold: float = 7.0
) -> Dict[str, Any]:
    """
    Evaluate schema with iterative refinement (up to max_attempts).

    This is the main entry point for schema evaluation in INJECTION flow.
    Parallel to evaluate_with_retry() in evaluation_loop.py for OUTPUT flow.

    Flow:
    1. Attempt 1: Generate schema from CSV
    2. Evaluate with Schema Judge
    3. If score >= threshold: Accept and return
    4. If score < threshold: Refine schema and retry
    5. Repeat up to max_attempts

    Args:
        file_path: Path to CSV file
        table_name: Target table name (auto-generated if None)
        schema_name: Database schema name
        max_attempts: Maximum refinement attempts
        confidence_threshold: Minimum score to accept (1-10 scale)

    Returns:
        Dict with evaluation result:
        {
            "status": "success" | "partial_success" | "failed",
            "schema_metadata": Dict | None,
            "ddl": str | None,
            "score": float,
            "attempts": int,
            "message": str,
            "evaluation_history": List[Dict]
        }
    """
    logger.info(f"[Schema Evaluation Loop] Starting evaluation for: {Path(file_path).name}")
    logger.info(f"[Schema Evaluation Loop] Max attempts: {max_attempts}, Threshold: {confidence_threshold}")

    # Import agents (local to avoid circular dependencies)
    from agents.new_sql.schema_agent import infer_schema_from_csv, generate_create_table_ddl
    from agents.new_sql.schema_judge import evaluate_schema
    from agents.new_sql.schema_refiner import refine_schema

    evaluation_history = []
    previous_schema = None
    previous_feedback = ""
    previous_issues = []
    best_schema = None
    best_score = 0.0

    # ========================================================================
    # Evaluation Loop: Up to max_attempts
    # ========================================================================

    for attempt_num in range(1, max_attempts + 1):
        logger.info(f"\n{'='*80}")
        logger.info(f"[Schema Evaluation Loop] ATTEMPT {attempt_num}/{max_attempts}")
        logger.info(f"{'='*80}")

        try:
            # ================================================================
            # STEP 1: Generate/Refine Schema
            # ================================================================

            if attempt_num == 1:
                # First attempt: Generate schema from CSV
                logger.info("[Step 1] Generating initial schema from CSV...")

                schema_metadata = await infer_schema_from_csv(
                    file_path=file_path,
                    table_name=table_name,
                    schema_name=schema_name
                )

                logger.info(f"[Step 1] Schema generated: {schema_metadata['table_name']} "
                           f"with {len(schema_metadata['columns'])} columns")

            else:
                # Retry attempts: Refine previous schema
                logger.info(f"[Step 1] Refining schema based on feedback (attempt {attempt_num})...")

                schema_metadata = await refine_schema(
                    file_path=file_path,
                    previous_schema=previous_schema,
                    feedback=previous_feedback,
                    issues=previous_issues,
                    attempt_num=attempt_num
                )

                logger.info(f"[Step 1] Schema refined")

            # Generate DDL
            ddl = generate_create_table_ddl(schema_metadata)

            # ================================================================
            # STEP 2: Evaluate Schema Quality
            # ================================================================

            logger.info("[Step 2] Evaluating schema with Schema Judge...")

            evaluation = await evaluate_schema(
                schema_metadata=schema_metadata,
                csv_file_path=file_path
            )

            score = evaluation["score"]
            passed = evaluation["passed"]
            feedback = evaluation["feedback"]
            issues = evaluation["issues"]

            logger.info(f"[Step 2] Evaluation complete: Score {score}/10, Passed: {passed}")

            # Track best schema
            if score > best_score:
                best_score = score
                best_schema = schema_metadata

            # Record evaluation
            evaluation_history.append({
                "attempt": attempt_num,
                "score": score,
                "passed": passed,
                "issues_count": len(issues),
                "feedback_summary": feedback[:200] + "..." if len(feedback) > 200 else feedback
            })

            # ================================================================
            # STEP 3: Check if Schema is Acceptable
            # ================================================================

            if score >= confidence_threshold:
                # Schema passed evaluation!
                logger.info(f"[Schema Evaluation Loop] ✅ Schema ACCEPTED on attempt {attempt_num}")
                logger.info(f"[Schema Evaluation Loop] Score: {score}/10 (threshold: {confidence_threshold})")

                return {
                    "status": "success",
                    "schema_metadata": schema_metadata,
                    "ddl": ddl,
                    "score": score,
                    "attempts": attempt_num,
                    "message": f"Schema validated successfully on attempt {attempt_num}",
                    "evaluation_history": evaluation_history,
                    "feedback": feedback
                }

            # ================================================================
            # STEP 4: Prepare for Retry (if not last attempt)
            # ================================================================

            if attempt_num < max_attempts:
                logger.warning(f"[Schema Evaluation Loop] ❌ Schema REJECTED (score: {score}/{confidence_threshold})")
                logger.warning(f"[Schema Evaluation Loop] Issues found: {len(issues)}")
                logger.info(f"[Schema Evaluation Loop] Preparing for retry attempt {attempt_num + 1}...")

                # Store for next iteration
                previous_schema = schema_metadata
                previous_feedback = feedback
                previous_issues = issues

            else:
                # Last attempt failed
                logger.error(f"[Schema Evaluation Loop] ❌ Schema evaluation FAILED after {max_attempts} attempts")
                logger.error(f"[Schema Evaluation Loop] Final score: {score}/{confidence_threshold}")

                # Return best schema found (even if below threshold)
                if best_schema:
                    logger.warning(f"[Schema Evaluation Loop] Returning best schema with score {best_score}/10")

                    return {
                        "status": "partial_success",
                        "schema_metadata": best_schema,
                        "ddl": generate_create_table_ddl(best_schema),
                        "score": best_score,
                        "attempts": max_attempts,
                        "message": f"Schema evaluation failed. Returning best attempt (score: {best_score}/10)",
                        "evaluation_history": evaluation_history,
                        "feedback": feedback,
                        "warning": "Schema quality below threshold, proceed with caution"
                    }
                else:
                    return {
                        "status": "failed",
                        "schema_metadata": None,
                        "ddl": None,
                        "score": score,
                        "attempts": max_attempts,
                        "message": f"Schema evaluation failed after {max_attempts} attempts",
                        "evaluation_history": evaluation_history,
                        "feedback": feedback
                    }

        except Exception as e:
            logger.error(f"[Schema Evaluation Loop] Error on attempt {attempt_num}: {e}", exc_info=True)

            # If first attempt fails, abort
            if attempt_num == 1:
                return {
                    "status": "failed",
                    "schema_metadata": None,
                    "ddl": None,
                    "score": 0.0,
                    "attempts": attempt_num,
                    "message": f"Schema generation failed: {str(e)}",
                    "evaluation_history": evaluation_history,
                    "error": str(e)
                }

            # If retry attempt fails, continue to next attempt
            logger.warning(f"[Schema Evaluation Loop] Attempt {attempt_num} failed, continuing...")
            continue

    # Should not reach here
    logger.error("[Schema Evaluation Loop] Unexpected end of evaluation loop")
    return {
        "status": "failed",
        "schema_metadata": None,
        "ddl": None,
        "score": 0.0,
        "attempts": max_attempts,
        "message": "Unexpected error in evaluation loop",
        "evaluation_history": evaluation_history
    }


# ============================================================================
# Test Function
# ============================================================================

async def test_schema_evaluation_loop():
    """Test the schema evaluation loop with sample CSV"""
    import tempfile
    import pandas as pd

    print("\n" + "="*80)
    print("TESTING SCHEMA EVALUATION LOOP")
    print("="*80)

    test_cases = [
        {
            "name": "Simple CSV - Should Pass on First Attempt",
            "data": {
                "Customer ID": [1, 2, 3, 4, 5],
                "Name": ["Alice", "Bob", "Charlie", "David", "Eve"],
                "Email": ["alice@example.com", "bob@example.com", "charlie@example.com",
                         "david@example.com", "eve@example.com"],
                "Age": [25, 30, 35, 40, 45],
                "Revenue": [100.50, 200.75, 150.25, 300.00, 250.50]
            },
            "expected_attempts": 1
        }
    ]

    for i, test in enumerate(test_cases, 1):
        print(f"\n{'='*80}")
        print(f"[Test {i}] {test['name']}")
        print(f"{'='*80}")

        # Create temp CSV
        df = pd.DataFrame(test['data'])

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, newline='') as f:
            df.to_csv(f.name, index=False)
            temp_file = f.name

        print(f"\nCSV: {len(df)} rows, {len(df.columns)} columns")

        try:
            # Run evaluation loop
            result = await evaluate_schema_with_retry(
                file_path=temp_file,
                table_name="test_customers",
                max_attempts=3,
                confidence_threshold=7.0
            )

            status = result["status"]
            score = result["score"]
            attempts = result["attempts"]

            print(f"\n[Result]")
            print(f"  Status: {status}")
            print(f"  Score: {score}/10")
            print(f"  Attempts: {attempts}")
            print(f"  Message: {result['message']}")

            if result["schema_metadata"]:
                print(f"\n[Schema Generated]")
                print(f"  Table: {result['schema_metadata']['table_name']}")
                print(f"  Columns: {len(result['schema_metadata']['columns'])}")

                print(f"\n[DDL]")
                print(result['ddl'])

            # Check evaluation history
            print(f"\n[Evaluation History]")
            for eval_record in result['evaluation_history']:
                print(f"  Attempt {eval_record['attempt']}: Score {eval_record['score']}/10, "
                     f"Issues: {eval_record['issues_count']}")

            # Verify expectations
            if status == "success":
                print(f"\n[OK] Schema evaluation successful!")
            else:
                print(f"\n[WARNING] Schema evaluation: {status}")

        except Exception as e:
            print(f"\n[FAIL] Error: {e}")
            import traceback
            traceback.print_exc()

        finally:
            Path(temp_file).unlink()

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test the schema evaluation loop"""
    import asyncio

    asyncio.run(test_schema_evaluation_loop())
