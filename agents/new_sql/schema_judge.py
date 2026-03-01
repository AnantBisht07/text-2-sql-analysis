"""
Schema Judge Agent - Schema Quality Evaluation

This agent evaluates the quality of inferred database schemas before data loading.
Similar to judge_agent.py but for schema validation instead of SQL query evaluation.

Phase 2: INJECTION Flow Enhancement - Schema Evaluation
"""

import os
import sys
from typing import Dict, Any, List
from pathlib import Path
from dotenv import load_dotenv
from agno.agent import Agent
from agno.models.openrouter import OpenRouter
from agno.db.sqlite import SqliteDb
from agno.eval.agent_as_judge import AgentAsJudgeEval
from agno.utils.log import logger
import pandas as pd

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')


# ============================================================================
# Database Setup for Schema Evaluations
# ============================================================================

def get_schema_eval_database() -> SqliteDb:
    """
    Get SQLite database for storing schema evaluation results.

    Returns:
        SqliteDb: Database instance for schema evaluations
    """
    data_dir = project_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    db_path = data_dir / "schema_evaluations.db"

    db = SqliteDb(db_file=str(db_path))
    logger.info(f"Schema evaluation database: SQLite at {db_path}")

    return db


# ============================================================================
# Schema Judge Evaluator Creation
# ============================================================================

def create_schema_judge_evaluator() -> AgentAsJudgeEval:
    """
    Create Agno AgentAsJudgeEval for database schema evaluation.

    Returns:
        AgentAsJudgeEval: Configured evaluator for schema quality assessment
    """
    # Get model from environment
    model_id = os.getenv("JUDGE_AGENT_MODEL", "deepseek/deepseek-chat")
    threshold = float(os.getenv("JUDGE_CONFIDENCE_THRESHOLD", "7.0"))

    # Create evaluator agent
    evaluator_agent = Agent(
        name="schema-quality-judge",
        model=OpenRouter(
            id=model_id,
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY")
        ),
        description="Expert database schema evaluator",
        instructions="""You are an expert database schema evaluator. Evaluate schemas based on:
1. Type Accuracy (40%): Are SQL types correct for the data? VARCHAR sizes appropriate? INTEGER vs NUMERIC?
2. Column Naming (20%): Are names meaningful, normalized, and semantic?
3. Data Fit (30%): Does schema accommodate actual data ranges and values?
4. Completeness (10%): All columns captured? Any missing or extra columns?

Be objective and constructive in your evaluation.""",
        markdown=False
    )

    # Get database for storing evaluations
    db = get_schema_eval_database()

    # Create AgentAsJudgeEval
    evaluation_criteria = """
Evaluate the database schema based on these criteria:

**Type Accuracy (40%)**: Are SQL data types correct for the data?
- VARCHAR lengths: Are they sufficient for actual data? Not too small (truncation) or wasteful (too large)?
- Numeric types: INTEGER vs NUMERIC chosen correctly based on decimal presence?
- Boolean detection: If data is yes/no, true/false, should it be BOOLEAN?
- Date/Time types: Are temporal columns detected as TIMESTAMP?

**Column Naming (20%)**: Are column names meaningful and well-formed?
- Semantic meaning: Do names preserve original semantic meaning?
- Normalization: Are names lowercase with underscores?
- No generic names: Avoid col_1, col_2, field_1, etc.

**Data Fit (30%)**: Does the schema accommodate the actual data?
- Range coverage: Can schema hold all values in the data?
- Null handling: Are nullable columns identified correctly?
- Unique constraints: Should any columns be UNIQUE or PRIMARY KEY?

**Completeness (10%)**: Is the schema complete and correct?
- All columns: Are all CSV columns represented?
- No missing data: Are column mappings correct?
- No errors: Schema can be created without SQL errors?

SCORING GUIDELINES:
- 9-10: Excellent schema, production-ready, no issues
- 7-8: Good schema, minor improvements possible
- 5-6: Acceptable schema, needs refinement
- 3-4: Poor schema, significant issues
- 1-2: Failed schema, major problems

Provide a score from 1-10.
"""

    evaluator = AgentAsJudgeEval(
        name="Database Schema Evaluation",
        criteria=evaluation_criteria,
        evaluator_agent=evaluator_agent,
        scoring_strategy="numeric",  # Score 1-10
        threshold=threshold,  # Pass if score >= threshold
        db=db
    )

    logger.info(f"Schema AgentAsJudgeEval created with threshold: {threshold}")

    return evaluator


# ============================================================================
# Schema Validation Logic
# ============================================================================

def validate_schema_types(
    schema_metadata: Dict[str, Any],
    csv_data: pd.DataFrame
) -> List[str]:
    """
    Validate that SQL types match actual CSV data.

    Args:
        schema_metadata: Schema metadata from Schema Agent
        csv_data: Actual CSV data

    Returns:
        List of validation issues found
    """
    issues = []

    for col in schema_metadata["columns"]:
        col_name = col["name"]
        original_name = col["original_name"]
        sql_type = col["type"]

        if original_name not in csv_data.columns:
            issues.append(f"Column '{original_name}' not found in CSV data")
            continue

        actual_data = csv_data[original_name].dropna()

        if len(actual_data) == 0:
            continue  # Skip empty columns

        # Validate VARCHAR lengths
        if "VARCHAR" in sql_type:
            try:
                max_length = int(sql_type.split("(")[1].split(")")[0])
                actual_max_length = actual_data.astype(str).str.len().max()

                if actual_max_length > max_length:
                    issues.append(
                        f"Column '{col_name}': VARCHAR({max_length}) too small, "
                        f"data has max length {actual_max_length}"
                    )
                elif max_length > actual_max_length * 3:
                    # Flag if VARCHAR is excessively large (>3x needed)
                    issues.append(
                        f"Column '{col_name}': VARCHAR({max_length}) unnecessarily large, "
                        f"data max length is {actual_max_length}"
                    )
            except (ValueError, IndexError):
                issues.append(f"Column '{col_name}': Invalid VARCHAR type format '{sql_type}'")

        # Validate INTEGER vs NUMERIC
        if sql_type == "INTEGER":
            # Check if data has decimals
            try:
                numeric_data = pd.to_numeric(actual_data, errors='coerce').dropna()
                has_decimals = (numeric_data % 1 != 0).any()

                if has_decimals:
                    issues.append(
                        f"Column '{col_name}': Type is INTEGER but data contains decimal values"
                    )
            except:
                pass

        # Validate BOOLEAN
        if sql_type == "BOOLEAN":
            unique_values = actual_data.unique()
            if len(unique_values) > 2:
                issues.append(
                    f"Column '{col_name}': Type is BOOLEAN but has {len(unique_values)} unique values"
                )

    return issues


def validate_column_names(schema_metadata: Dict[str, Any]) -> List[str]:
    """
    Validate that column names are meaningful and well-formed.

    Args:
        schema_metadata: Schema metadata

    Returns:
        List of naming issues found
    """
    issues = []

    for col in schema_metadata["columns"]:
        col_name = col["name"]
        original_name = col["original_name"]

        # Check for generic names
        if col_name.startswith("col_") and col_name[4:].isdigit():
            issues.append(
                f"Column '{col_name}': Generic name, lost semantic meaning from '{original_name}'"
            )

        # Check for very short names (unless original was also short)
        if len(col_name) <= 2 and len(original_name) > 2:
            issues.append(
                f"Column '{col_name}': Name too short, lost context from '{original_name}'"
            )

        # Check for name collisions after normalization
        # (This would be caught by SQL, but good to flag early)

    return issues


def validate_schema_completeness(
    schema_metadata: Dict[str, Any],
    csv_data: pd.DataFrame
) -> List[str]:
    """
    Validate that schema captures all CSV columns.

    Args:
        schema_metadata: Schema metadata
        csv_data: CSV data

    Returns:
        List of completeness issues found
    """
    issues = []

    # Get original column names from schema
    schema_columns = {col["original_name"] for col in schema_metadata["columns"]}
    csv_columns = set(csv_data.columns)

    # Check for missing columns
    missing_columns = csv_columns - schema_columns
    if missing_columns:
        issues.append(
            f"Schema missing columns: {', '.join(missing_columns)}"
        )

    # Check for extra columns (shouldn't happen, but check anyway)
    extra_columns = schema_columns - csv_columns
    if extra_columns:
        issues.append(
            f"Schema has extra columns not in CSV: {', '.join(extra_columns)}"
        )

    return issues


# ============================================================================
# Schema Evaluation
# ============================================================================

async def evaluate_schema(
    schema_metadata: Dict[str, Any],
    csv_file_path: str
) -> Dict[str, Any]:
    """
    Evaluate a database schema using Schema Judge.

    Args:
        schema_metadata: Schema metadata from Schema Agent
        csv_file_path: Path to original CSV file for validation

    Returns:
        Dict with evaluation result:
        {
            "score": float (1-10),
            "passed": bool,
            "feedback": str,
            "issues": List[str],
            "suggestions": List[str],
            "confidence": float
        }
    """
    logger.info("[Schema Judge] Evaluating schema quality...")

    try:
        # Load CSV data for validation
        csv_data = pd.read_csv(csv_file_path)

        # Run validation checks
        type_issues = validate_schema_types(schema_metadata, csv_data)
        naming_issues = validate_column_names(schema_metadata)
        completeness_issues = validate_schema_completeness(schema_metadata, csv_data)

        all_issues = type_issues + naming_issues + completeness_issues

        logger.info(f"[Schema Judge] Found {len(all_issues)} validation issues")

        # Build evaluation input/output for AgentAsJudgeEval
        eval_input = f"""CSV File: {Path(csv_file_path).name}
Rows: {len(csv_data)}
Columns: {len(csv_data.columns)}

Inferred Schema:
Table: {schema_metadata['schema_name']}.{schema_metadata['table_name']}
Columns: {len(schema_metadata['columns'])}
"""

        # Format columns for evaluation
        columns_str = "\n".join([
            f"  - {col['name']}: {col['type']} (from '{col['original_name']}')"
            for col in schema_metadata['columns']
        ])

        eval_output = f"""Schema Definition:
{columns_str}

Validation Issues Found: {len(all_issues)}
"""

        if all_issues:
            eval_output += "\nIssues:\n" + "\n".join(f"- {issue}" for issue in all_issues[:5])
            if len(all_issues) > 5:
                eval_output += f"\n... and {len(all_issues) - 5} more issues"

        # Create evaluator
        evaluator = create_schema_judge_evaluator()

        # Run evaluation
        logger.info("[Schema Judge] Running AgentAsJudgeEval...")

        evaluation_result = evaluator.run(
            input=eval_input,
            output=eval_output,
            print_results=False
        )

        # Extract result
        if hasattr(evaluation_result, 'results') and len(evaluation_result.results) > 0:
            individual_result = evaluation_result.results[0]

            score = individual_result.score if hasattr(individual_result, 'score') else 5
            passed = individual_result.passed if hasattr(individual_result, 'passed') else False

            # Get feedback
            feedback = ""
            if hasattr(individual_result, 'explanation'):
                feedback = individual_result.explanation
            elif hasattr(individual_result, 'feedback'):
                feedback = individual_result.feedback
            elif hasattr(individual_result, 'response'):
                feedback = str(individual_result.response)
            else:
                feedback = f"Schema evaluation complete. Score: {score}/10"
        else:
            logger.warning("[Schema Judge] No results in evaluation_result.results")
            score = 5
            passed = False
            feedback = "No evaluation results returned"

        # Add validation issues to feedback
        if all_issues:
            feedback += f"\n\nValidation Issues ({len(all_issues)}):\n"
            feedback += "\n".join(f"- {issue}" for issue in all_issues[:10])
            if len(all_issues) > 10:
                feedback += f"\n... and {len(all_issues) - 10} more issues"

        logger.info(f"[Schema Judge] Score: {score}/10, Passed: {passed}")

        # Generate suggestions based on issues
        suggestions = []
        if type_issues:
            suggestions.append("Review and adjust SQL data types based on actual data")
        if naming_issues:
            suggestions.append("Improve column naming to preserve semantic meaning")
        if completeness_issues:
            suggestions.append("Ensure all CSV columns are included in schema")

        return {
            "score": score,
            "passed": passed,
            "accept": passed,
            "feedback": feedback,
            "issues": all_issues,
            "suggestions": suggestions,
            "confidence": 0.9 if passed else 0.6,
            "validation_summary": {
                "type_issues": len(type_issues),
                "naming_issues": len(naming_issues),
                "completeness_issues": len(completeness_issues),
                "total_issues": len(all_issues)
            }
        }

    except Exception as e:
        logger.error(f"[Schema Judge] Evaluation error: {e}", exc_info=True)

        return {
            "score": 5,
            "passed": False,
            "accept": False,
            "feedback": f"Schema evaluation failed: {str(e)}",
            "issues": [str(e)],
            "suggestions": ["Fix evaluation errors before proceeding"],
            "confidence": 0.5
        }


# ============================================================================
# Test Function
# ============================================================================

async def test_schema_judge():
    """Test the schema judge with sample schemas"""
    import tempfile

    print("\n" + "="*80)
    print("TESTING SCHEMA JUDGE AGENT")
    print("="*80)

    test_cases = [
        {
            "name": "Good Schema",
            "csv_data": {
                "Customer ID": [1, 2, 3],
                "Name": ["Alice", "Bob", "Charlie"],
                "Email": ["alice@example.com", "bob@example.com", "charlie@example.com"],
                "Age": [25, 30, 35],
                "Revenue": [100.50, 200.75, 150.25]
            },
            "schema": {
                "table_name": "customers",
                "schema_name": "public",
                "columns": [
                    {"name": "customer_id", "type": "INTEGER", "original_name": "Customer ID"},
                    {"name": "name", "type": "VARCHAR(100)", "original_name": "Name"},
                    {"name": "email", "type": "VARCHAR(255)", "original_name": "Email"},
                    {"name": "age", "type": "INTEGER", "original_name": "Age"},
                    {"name": "revenue", "type": "NUMERIC", "original_name": "Revenue"}
                ]
            },
            "expected_pass": True
        },
        {
            "name": "Bad Schema - VARCHAR Too Small",
            "csv_data": {
                "Email": ["alice@verylongemailaddress.com", "bob@anotherverylongemailaddress.com"]
            },
            "schema": {
                "table_name": "users",
                "schema_name": "public",
                "columns": [
                    {"name": "email", "type": "VARCHAR(20)", "original_name": "Email"}  # Too small!
                ]
            },
            "expected_pass": False
        }
    ]

    results = []

    for i, test in enumerate(test_cases, 1):
        print(f"\n[Test {i}] {test['name']}")

        # Create temp CSV
        df = pd.DataFrame(test['csv_data'])
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, newline='') as f:
            df.to_csv(f.name, index=False)
            temp_file = f.name

        try:
            evaluation = await evaluate_schema(
                schema_metadata=test['schema'],
                csv_file_path=temp_file
            )

            score = evaluation['score']
            passed = evaluation['passed']
            issues = evaluation['issues']

            expected_pass = test['expected_pass']
            correct = (passed == expected_pass)

            status = "[OK]" if correct else "[FAIL]"

            print(f"  {status} Score: {score}/10, Passed: {passed} (expected: {expected_pass})")
            print(f"  Issues Found: {len(issues)}")
            if issues:
                for issue in issues[:3]:
                    print(f"    - {issue}")

            results.append({
                "test": test['name'],
                "score": score,
                "correct": correct,
                "passed": passed
            })

        except Exception as e:
            print(f"  [FAIL] Error: {e}")
            results.append({
                "test": test['name'],
                "score": 0,
                "correct": False,
                "passed": False
            })

        finally:
            Path(temp_file).unlink()

    # Summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)

    passed = sum(1 for r in results if r['correct'])
    total = len(results)

    print(f"\nTests Passed: {passed}/{total} ({100*passed/total:.0f}%)")

    for result in results:
        status = "[OK]" if result['correct'] else "[FAIL]"
        print(f"  {status} {result['test']}: Score {result['score']}/10")

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test the schema judge"""
    import asyncio

    asyncio.run(test_schema_judge())
